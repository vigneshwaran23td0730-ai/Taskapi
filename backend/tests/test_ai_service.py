import httpx
import pytest

from app.config import Settings
from app.exceptions import AIProviderError
from app.services.ai_service import AIService


@pytest.mark.asyncio
async def test_ai_service_mock_fallback() -> None:
    settings = Settings(
        ai_provider="auto",
        allow_mock_fallback=True,
        openai_api_key="",
        gemini_api_key="",
    )
    service = AIService(settings)
    result = await service.ask("What is FastAPI?")
    assert result.provider == "mock"
    assert "FastAPI" in result.answer


@pytest.mark.asyncio
async def test_ai_service_unconfigured_error() -> None:
    settings = Settings(
        ai_provider="auto",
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
