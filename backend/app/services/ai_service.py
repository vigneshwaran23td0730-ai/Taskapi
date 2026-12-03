from dataclasses import dataclass
import logging

import httpx
from fastapi import status

from app.config import Settings, get_settings
from app.exceptions import AIProviderError

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AIResult:
    answer: str
    provider: str
    model_used: str


class AIService:
    """Abstraction over OpenAI, Google Gemini, and local demo fallback."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def resolve_provider(self) -> str:
        provider = self.settings.ai_provider
        if provider != "auto":
            return provider
        if self.settings.openai_api_key.strip():
            return "openai"
        if self.settings.gemini_api_key.strip():
            return "gemini"
        if self.settings.allow_mock_fallback:
            return "mock"
        raise AIProviderError(
            message="No AI provider API key is configured. Set OPENAI_API_KEY or GEMINI_API_KEY.",
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    async def ask(
        self,
        question: str,
        history: list[tuple[str, str]] | None = None,
    ) -> AIResult:
        """Send a question (and optional recent history) to the configured AI provider."""
        provider = self.resolve_provider()
        if provider == "openai":
            return await self._ask_openai(question, history or [])
        if provider == "gemini":
            return await self._ask_gemini(question, history or [])
        if provider == "mock":
            return self._ask_mock(question)
        raise AIProviderError(
            message=f"Unsupported AI provider: {provider}",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    async def _ask_openai(
        self,
        question: str,
        history: list[tuple[str, str]],
    ) -> AIResult:
        api_key = self.settings.openai_api_key.strip()
        if not api_key:
            raise AIProviderError(
                message="OPENAI_API_KEY is not configured.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        messages: list[dict[str, str]] = [
            {"role": "system", "content": self.settings.ai_system_prompt}
        ]
        for prev_q, prev_a in history[-4:]:
            messages.append({"role": "user", "content": prev_q})
            messages.append({"role": "assistant", "content": prev_a})
        messages.append({"role": "user", "content": question})

        base_url = self.settings.openai_base_url.rstrip("/")
        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.settings.openai_model,
            "messages": messages,
            "temperature": 0.7,
        }

        data = await self._post_json(url=url, headers=headers, payload=payload, provider="openai")
        try:
            content = data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, AttributeError, TypeError) as exc:
            logger.error("Unexpected OpenAI response payload: %s", data)
            raise AIProviderError("Received an invalid response format from OpenAI.") from exc

        if not content:
            raise AIProviderError("OpenAI returned an empty response.")

        return AIResult(
            answer=content,
            provider="openai",
            model_used=data.get("model", self.settings.openai_model),
        )

    async def _ask_gemini(
        self,
        question: str,
        history: list[tuple[str, str]],
    ) -> AIResult:
        api_key = self.settings.gemini_api_key.strip()
        if not api_key:
            raise AIProviderError(
                message="GEMINI_API_KEY is not configured.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        model = self.settings.gemini_model
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        }

        contents: list[dict[str, object]] = []
        for prev_q, prev_a in history[-4:]:
            contents.append({"role": "user", "parts": [{"text": prev_q}]})
            contents.append({"role": "model", "parts": [{"text": prev_a}]})
        contents.append({"role": "user", "parts": [{"text": question}]})

        payload = {
            "system_instruction": {"parts": [{"text": self.settings.ai_system_prompt}]},
            "contents": contents,
        }

        data = await self._post_json(url=url, headers=headers, payload=payload, provider="gemini")
        try:
            parts = data["candidates"][0]["content"]["parts"]
            text_chunks = [part["text"] for part in parts if "text" in part]
            content = "\n".join(text_chunks).strip()
        except (KeyError, IndexError, TypeError) as exc:
            logger.error("Unexpected Gemini response payload: %s", data)
            raise AIProviderError("Received an invalid response format from Gemini.") from exc

        if not content:
            raise AIProviderError("Gemini returned an empty response.")

        return AIResult(
            answer=content,
            provider="gemini",
            model_used=model,
        )

    async def _post_json(
        self,
        url: str,
        headers: dict[str, str],
        payload: dict[str, object],
        provider: str,
    ) -> dict:
        try:
            async with httpx.AsyncClient(timeout=self.settings.ai_timeout_seconds) as client:
                response = await client.post(url, headers=headers, json=payload)
        except httpx.TimeoutException as exc:
            raise AIProviderError(
                message=f"The {provider} API request timed out. Please try again.",
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            ) from exc
        except httpx.HTTPError as exc:
            logger.exception("Network error calling %s API: %s", provider, exc)
            raise AIProviderError(
                message=f"Could not reach the {provider} API.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            ) from exc

        if response.status_code >= 400:
            logger.warning("%s API returned HTTP %s: %s", provider, response.status_code, response.text[:300])
            if response.status_code in (401, 403):
                raise AIProviderError(
                    message=f"Authentication with {provider} API failed. Check your API key.",
                    status_code=status.HTTP_502_BAD_GATEWAY,
                )
            if response.status_code == 429:
                raise AIProviderError(
                    message=f"Rate limit exceeded on {provider} API. Please retry shortly.",
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                )
            raise AIProviderError(
                message=f"Upstream {provider} API returned status {response.status_code}.",
                status_code=status.HTTP_502_BAD_GATEWAY,
            )

        try:
            return response.json()
        except ValueError as exc:
            raise AIProviderError(f"Invalid JSON received from {provider} API.") from exc

    def _ask_mock(self, question: str) -> AIResult:
        lowered = question.lower()
        if any(greet in lowered for greet in ("hello", "hi", "hey")):
            answer = (
                "Hello! I'm running in local demo mode because no OPENAI_API_KEY or "
                "GEMINI_API_KEY is configured yet. Your question and this response are still "
                "authenticated with JWT and persisted in the database. Ask me anything!"
            )
        elif "fastapi" in lowered or "jwt" in lowered or "postgres" in lowered:
            answer = (
                f"Demo Assistant Answer to: \"{question}\"\n\n"
                "This backend uses FastAPI with Pydantic validation, bcrypt password hashing, "
                "HS256 JWT bearer tokens, and SQLAlchemy + PostgreSQL persistence. "
                "To switch to live LLM responses, set OPENAI_API_KEY or GEMINI_API_KEY in `.env`."
            )
        else:
            answer = (
                f"[Local Demo Mode] Received your question: \"{question}\"\n\n"
                "Everything in the auth, PostgreSQL persistence, and chat history pipeline is live. "
                "Configure OPENAI_API_KEY or GEMINI_API_KEY in your environment to receive "
                "live model completions."
            )
        return AIResult(
            answer=answer,
            provider="mock",
            model_used="demo-assistant-v1",
        )


def get_ai_service() -> AIService:
    return AIService()
