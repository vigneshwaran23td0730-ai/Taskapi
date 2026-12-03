import ast
from dataclasses import dataclass
import logging
import math
import operator
import re

import httpx
from fastapi import status

from app.config import Settings, get_settings
from app.exceptions import AIProviderError

logger = logging.getLogger(__name__)

_SAFE_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_SAFE_UNARY = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}
_SAFE_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
}

_KNOWLEDGE_BASE: list[tuple[tuple[str, ...], str]] = [
    (
        ("python",),
        "**Python** is a high-level, interpreted, general-purpose programming language created by Guido van Rossum (1991). "
        "It emphasizes readability with clean indentation-based syntax, dynamic typing, and automatic memory management.\n\n"
        "**Why Python is widely used:**\n"
        "- **Backend & APIs**: FastAPI, Django, Flask\n"
        "- **AI & Data Science**: PyTorch, TensorFlow, scikit-learn, pandas, NumPy\n"
        "- **Automation & Scripting**: DevOps, testing, and CLI tooling\n\n"
        "Example:\n"
        "```python\ndef greet(name: str) -> str:\n    return f'Hello, {name}!'\n```",
    ),
    (
        ("artificial intelligence", "what is ai", "about ai", "explain ai", " ai "),
        "**Artificial Intelligence (AI)** is the field of computer science focused on building systems that can perform tasks "
        "typically requiring human intelligence — such as understanding language, recognizing patterns, reasoning, and decision-making.\n\n"
        "**Key Subfields:**\n"
        "- **Machine Learning (ML)**: Algorithms that learn patterns from data instead of hard-coded rules.\n"
        "- **Deep Learning**: Multi-layer neural networks used for vision, speech, and Large Language Models (LLMs).\n"
        "- **Natural Language Processing (NLP)**: Understanding and generating human text (e.g., GPT, Gemini).\n"
        "- **Computer Vision**: Interpreting images and video.",
    ),
    (
        ("machine learning", "deep learning", "neural network"),
        "**Machine Learning (ML)** is a subset of AI where models learn patterns from historical data to make predictions or decisions.\n\n"
        "**Main Types:**\n"
        "1. **Supervised Learning**: Learns from labeled examples (classification, regression).\n"
        "2. **Unsupervised Learning**: Finds hidden structure in unlabeled data (clustering, dimensionality reduction).\n"
        "3. **Reinforcement Learning**: Learns optimal actions through trial, feedback, and rewards.",
    ),
    (
        ("fastapi",),
        "**FastAPI** is a modern, high-performance Python web framework for building APIs based on standard Python type hints.\n\n"
        "**Key Strengths:**\n"
        "- Automatic request/response validation via **Pydantic**\n"
        "- Built-in interactive **Swagger UI** (`/docs`) and **ReDoc** (`/redoc`) from OpenAPI\n"
        "- Native `async`/`await` support on Starlette & Uvicorn\n"
        "- Clean dependency injection (`Depends`) for auth and database sessions",
    ),
    (
        ("jwt", "json web token", "authentication", "bearer token"),
        "**JWT (JSON Web Token)** is a compact, URL-safe, digitally signed token (`header.payload.signature`) used for stateless authentication.\n\n"
        "**How it works in this app:**\n"
        "1. User registers or logs in via `POST /auth/register` or `POST /auth/login`.\n"
        "2. Backend verifies the `bcrypt` password hash and signs a JWT with `HS256` + `JWT_SECRET_KEY`.\n"
        "3. Client sends `Authorization: Bearer <token>` on protected routes (`GET /users/me`, `POST /chat/ask`, `GET /chat/history`).\n"
        "4. FastAPI validates the signature & expiry (`exp`) and loads the user from the database.",
    ),
    (
        ("postgresql", "postgres", "sql", "database", "schema"),
        "**PostgreSQL** is a powerful, open-source object-relational database management system (ORDBMS) known for ACID compliance, "
        "strict data integrity, rich indexing, and JSON/full-text support.\n\n"
        "**In this project (`database/schema.sql`):**\n"
        "- `users`: Stores `id`, `username`, `email`, `hashed_password`, and timestamps.\n"
        "- `chat_messages`: Stores `id`, `user_id` (foreign key to `users.id` with `ON DELETE CASCADE`), `question`, `answer`, `provider`, `model_used`, and `created_at`.",
    ),
    (
        ("docker", "container", "compose"),
        "**Docker** packages an application and its dependencies into portable containers so it runs identically across machines.\n\n"
        "**In this project (`docker-compose.yml`):**\n"
        "- `db`: PostgreSQL 16 container initialized from `database/schema.sql`\n"
        "- `backend`: Python 3.13 + FastAPI Uvicorn container on port `8000`\n"
        "- `frontend`: React production build served by Nginx on port `3000` with `/api` proxying",
    ),
    (
        ("react", "typescript", "frontend", "vite"),
        "**React + TypeScript + Vite** powers the frontend UI of this project:\n"
        "- **React** builds reusable interactive components (`AuthForm`, `ChatInterface`, `Navbar`).\n"
        "- **TypeScript** enforces compile-time type safety matching the FastAPI response schemas.\n"
        "- **Vite** provides fast local HMR and optimized production bundles served by Nginx in Docker.",
    ),
    (
        ("rest api", "http", "swagger", "openapi"),
        "**REST APIs** use standard HTTP methods (`GET`, `POST`, `PUT`, `DELETE`) and status codes (`200`, `201`, `401`, `404`, `422`) over JSON.\n\n"
        "FastAPI automatically generates an **OpenAPI** specification and serves **Swagger UI** at `/docs` so every endpoint can be inspected and tested interactively.",
    ),
    (
        ("git", "github"),
        "**Git** is a distributed version control system for tracking source code changes, branching, and collaboration, while **GitHub** hosts remote Git repositories.\n\n"
        "Common workflow: `git status` -> `git add -A` -> `git commit -m \"message\"` -> `git push origin main`.",
    ),
]


def _safe_eval_math(question: str) -> str | None:
    """Safely evaluate basic math expressions if the user asks a calculation."""
    cleaned = question.lower().strip().rstrip("?=")
    cleaned = re.sub(r"^(what is|calculate|compute|eval|solve)\s+", "", cleaned).strip()
    if not cleaned or not re.fullmatch(r"[0-9+\-*/%().,\s\w]+", cleaned):
        return None
    if not re.search(r"\d", cleaned):
        return None
    if not re.search(r"[+\-*/%]|sqrt\(", cleaned):
        return None
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError:
        return None

    def _eval(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPERATORS:
            left = _eval(node.left)
            right = _eval(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 1000:
                raise ValueError("Exponent too large")
            return float(_SAFE_OPERATORS[type(node.op)](left, right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_UNARY:
            return float(_SAFE_UNARY[type(node.op)](_eval(node.operand)))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            func = _SAFE_FUNCS.get(node.func.id)
            if func is None or len(node.args) != 1 or node.keywords:
                raise ValueError("Unsupported function")
            return float(func(_eval(node.args[0])))
        raise ValueError("Unsupported expression")

    try:
        result = _eval(tree)
    except Exception:
        return None

    formatted = str(int(result)) if result.is_integer() else f"{result:.6g}"
    return f"The result of `{cleaned}` is **{formatted}**."


@dataclass(frozen=True)
class AIResult:
    answer: str
    provider: str
    model_used: str


class AIService:
    """Abstraction over OpenAI, Google Gemini, and built-in fallback assistant."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def resolve_provider(
        self,
        override_provider: str | None = None,
        override_api_key: str | None = None,
    ) -> str:
        provider = override_provider or self.settings.ai_provider
        key = (override_api_key or "").strip()

        if provider == "auto":
            if key:
                return "gemini" if key.startswith("AIza") else "openai"
            if self.settings.openai_api_key.strip():
                return "openai"
            if self.settings.gemini_api_key.strip():
                return "gemini"
            if self.settings.allow_free_ai:
                return "free"
            if self.settings.allow_mock_fallback:
                return "mock"
            raise AIProviderError(
                message="No AI provider API key is configured. Set OPENAI_API_KEY or GEMINI_API_KEY.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return provider

    async def ask(
        self,
        question: str,
        history: list[tuple[str, str]] | None = None,
        override_provider: str | None = None,
        override_api_key: str | None = None,
        override_model: str | None = None,
    ) -> AIResult:
        """Send a question (and optional recent history) to the configured AI provider."""
        provider = self.resolve_provider(
            override_provider=override_provider,
            override_api_key=override_api_key,
        )
        if provider == "openai":
            return await self._ask_openai(
                question,
                history or [],
                api_key_override=override_api_key,
                model_override=override_model,
            )
        if provider == "gemini":
            return await self._ask_gemini(
                question,
                history or [],
                api_key_override=override_api_key,
                model_override=override_model,
            )
        if provider == "free":
            try:
                return await self._ask_free(
                    question,
                    history or [],
                    model_override=override_model,
                )
            except AIProviderError as exc:
                explicit_free = (override_provider or self.settings.ai_provider) == "free"
                if explicit_free or not self.settings.allow_mock_fallback:
                    raise
                logger.warning("Free AI API unavailable (%s); using built-in fallback.", exc.message)
                return self._ask_mock(question)
        if provider == "mock":
            return self._ask_mock(question)
        raise AIProviderError(
            message=f"Unsupported AI provider: {provider}",
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    def _build_openai_messages(
        self,
        question: str,
        history: list[tuple[str, str]],
    ) -> list[dict[str, str]]:
        messages: list[dict[str, str]] = [
            {"role": "system", "content": self.settings.ai_system_prompt}
        ]
        for prev_q, prev_a in history[-4:]:
            messages.append({"role": "user", "content": prev_q})
            messages.append({"role": "assistant", "content": prev_a})
        messages.append({"role": "user", "content": question})
        return messages

    async def _ask_free(
        self,
        question: str,
        history: list[tuple[str, str]],
        model_override: str | None = None,
    ) -> AIResult:
        model = (model_override or self.settings.free_ai_model).strip()
        payload = {
            "model": model,
            "messages": self._build_openai_messages(question, history),
            "temperature": 0.7,
        }
        data = await self._post_json(
            url=self.settings.free_ai_url,
            headers={"Content-Type": "application/json"},
            payload=payload,
            provider="pollinations-free",
        )
        try:
            content = data["choices"][0]["message"]["content"].strip()
        except (KeyError, IndexError, AttributeError, TypeError) as exc:
            logger.error("Unexpected free AI response payload: %s", data)
            raise AIProviderError("Received an invalid response format from the free AI API.") from exc

        if not content:
            raise AIProviderError("Free AI API returned an empty response.")

        return AIResult(
            answer=content,
            provider="pollinations-free",
            model_used=data.get("model", model),
        )

    async def _ask_openai(
        self,
        question: str,
        history: list[tuple[str, str]],
        api_key_override: str | None = None,
        model_override: str | None = None,
    ) -> AIResult:
        api_key = (api_key_override or self.settings.openai_api_key).strip()
        if not api_key:
            raise AIProviderError(
                message="OPENAI_API_KEY is not configured.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        model = (model_override or self.settings.openai_model).strip()
        messages = self._build_openai_messages(question, history)

        base_url = self.settings.openai_base_url.rstrip("/")
        url = f"{base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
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
            model_used=data.get("model", model),
        )

    async def _ask_gemini(
        self,
        question: str,
        history: list[tuple[str, str]],
        api_key_override: str | None = None,
        model_override: str | None = None,
    ) -> AIResult:
        api_key = (api_key_override or self.settings.gemini_api_key).strip()
        if not api_key:
            raise AIProviderError(
                message="GEMINI_API_KEY is not configured.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        model = (model_override or self.settings.gemini_model).strip()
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
        padded = f" {re.sub(r'[^a-z0-9]+', ' ', question.lower()).strip()} "

        if any(f" {greet} " in padded for greet in ("hi", "hii", "hello", "hey")):
            answer = (
                "Hello! I'm ready to help. Right now no external OpenAI or Gemini API key is set, "
                "so I'm running in built-in assistant mode (capable of answering Python, AI/ML, "
                "FastAPI, JWT, SQL/PostgreSQL, Docker, React, and math questions). "
                "Click **AI Key** in the top bar anytime to connect your own Gemini or OpenAI key!"
            )
            return AIResult(answer=answer, provider="mock", model_used="built-in-assistant")

        math_answer = _safe_eval_math(question)
        if math_answer:
            return AIResult(answer=math_answer, provider="mock", model_used="built-in-assistant")

        for keywords, response_text in _KNOWLEDGE_BASE:
            if any(
                (kw in padded) if kw.startswith(" ") else (kw in padded)
                for kw in keywords
            ):
                return AIResult(
                    answer=response_text,
                    provider="mock",
                    model_used="built-in-assistant",
                )

        answer = (
            f"You asked: \"{question}\"\n\n"
            "I'm currently running in **Built-in Demo Mode** (no `OPENAI_API_KEY` or `GEMINI_API_KEY` configured yet), "
            "which only includes offline knowledge for tech topics (Python, AI/ML, FastAPI, JWT, PostgreSQL, Docker, React) and math.\n\n"
            "**To get live AI answers for any open-ended question:**\n"
            "1. Click **AI Key** in the top navigation bar and paste a **Google Gemini** or **OpenAI** API key, **or**\n"
            "2. Add `GEMINI_API_KEY` or `OPENAI_API_KEY` in `.env` and restart the backend."
        )
        return AIResult(
            answer=answer,
            provider="mock",
            model_used="built-in-assistant",
        )


def get_ai_service() -> AIService:
    return AIService()
