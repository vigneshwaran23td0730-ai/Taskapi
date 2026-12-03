import httpx
import pytest

from app.config import Settings
from app.exceptions import AIProviderError
from app.services.ai_service import AIService


@pytest.mark.asyncio
async def test_ai_service_mock_fallback() -> None:
    settings = Settings(
        ai_provider="auto",
        allow_free_ai=False,
        allow_mock_fallback=True,
        openai_api_key="",
        gemini_api_key="",
    )
    service = AIService(settings)
    python_res = await service.ask("what is python")
    assert python_res.provider == "mock"
    assert "Guido van Rossum" in python_res.answer

    ai_res = await service.ask("what is ai")
    assert "Artificial Intelligence" in ai_res.answer

    math_res = await service.ask("what is 25 * 4 + 10?")
    assert "110" in math_res.answer


@pytest.mark.asyncio
async def test_ai_service_auto_uses_free_provider_and_parses_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def fake_post_json(self, url, headers, payload, provider):
        assert provider == "pollinations-free"
        assert "text.pollinations.ai" in url
        assert payload["messages"][-1]["content"] == "what is java?"
        return {
            "model": "gpt-6-luna-classic",
            "choices": [
                {"message": {"content": "Java is an object-oriented programming language."}}
            ],
        }

    monkeypatch.setattr(AIService, "_post_json", fake_post_json)
    settings = Settings(
        ai_provider="auto",
        allow_free_ai=True,
        openai_api_key="",
        gemini_api_key="",
    )
    service = AIService(settings)
    assert service.resolve_provider() == "free"
    result = await service.ask("what is java?")
    assert result.provider == "pollinations-free"
    assert "Java is an object-oriented" in result.answer


@pytest.mark.asyncio
async def test_ai_service_auto_detects_override_gemini_key() -> None:
    settings = Settings(ai_provider="auto", allow_mock_fallback=True)
    service = AIService(settings)
    assert service.resolve_provider(override_api_key="AIzaFakeKey123") == "gemini"
    assert service.resolve_provider(override_api_key="sk-FakeKey123") == "openai"


@pytest.mark.asyncio
async def test_ai_service_unconfigured_error() -> None:
    settings = Settings(
        ai_provider="auto",
        allow_free_ai=False,
        allow_mock_fallback=False,
        openai_api_key="",
        gemini_api_key="",
    )
    service = AIService(settings)
    with pytest.raises(AIProviderError) as exc_info:
        await service.ask("Hello")
    assert exc_info.value.status_code == 503


@pytest.mark.asyncio
async def test_ai_service_openai_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_post_json(self, url, headers, payload, provider):
        assert provider == "openai"
        assert url.endswith("/chat/completions")
        assert payload["model"] == "gpt-4o-mini"
        assert payload["messages"][-1]["content"] == "Explain JWT"
        return {
            "model": "gpt-4o-mini",
            "choices": [{"message": {"content": "JWT stands for JSON Web Token."}}],
        }

    monkeypatch.setattr(AIService, "_post_json", fake_post_json)
    settings = Settings(ai_provider="openai", openai_api_key="sk-test-key")
    result = await AIService(settings).ask("Explain JWT")
    assert result.provider == "openai"
    assert result.answer == "JWT stands for JSON Web Token."


@pytest.mark.asyncio
async def test_ai_service_gemini_parsing(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_post_json(self, url, headers, payload, provider):
        assert provider == "gemini"
        assert "generateContent" in url
        assert headers["x-goog-api-key"] == "gem-test-key"
        return {
            "candidates": [
                {"content": {"parts": [{"text": "PostgreSQL is an ACID-compliant RDBMS."}]}}
            ]
        }

    monkeypatch.setattr(AIService, "_post_json", fake_post_json)
    settings = Settings(ai_provider="gemini", gemini_api_key="gem-test-key")
    result = await AIService(settings).ask("What is PostgreSQL?")
    assert result.provider == "gemini"
    assert result.answer == "PostgreSQL is an ACID-compliant RDBMS."


@pytest.mark.asyncio
async def test_ai_service_post_json_http_error(monkeypatch: pytest.MonkeyPatch) -> None:
    transport = httpx.MockTransport(
        lambda request: httpx.Response(401, json={"error": "invalid_api_key"})
    )
    real_async_client = httpx.AsyncClient

    class PatchedClient(real_async_client):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = transport
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", PatchedClient)
    settings = Settings(ai_provider="openai", openai_api_key="bad-key")
    with pytest.raises(AIProviderError) as exc_info:
        await AIService(settings).ask("Hello")
    assert exc_info.value.status_code == 502
