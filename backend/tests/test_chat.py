from fastapi.testclient import TestClient

from app.exceptions import AIProviderError
from app.services.ai_service import AIService, get_ai_service
from tests.conftest import register_and_get_headers


class FailingAIService(AIService):
    async def ask(self, question: str, history=None, **kwargs):
        raise AIProviderError("Simulated upstream outage", status_code=502)


def test_ask_and_retrieve_chat_history(client: TestClient) -> None:
    headers = register_and_get_headers(client)

    ask1 = client.post("/chat/ask", json={"question": "First question?"}, headers=headers)
    assert ask1.status_code == 201
    msg1 = ask1.json()
    assert msg1["question"] == "First question?"
    assert "Mocked AI response" in msg1["answer"]
    assert msg1["provider"] == "openai"

    ask2 = client.post("/chat/ask", json={"question": "Second question?"}, headers=headers)
    assert ask2.status_code == 201

    hist_desc = client.get("/chat/history?limit=10&offset=0&order=desc", headers=headers)
    assert hist_desc.status_code == 200
    body = hist_desc.json()
    assert body["total"] == 2
    assert len(body["items"]) == 2
    assert body["items"][0]["question"] == "Second question?"

    hist_asc = client.get("/chat/history?order=asc", headers=headers)
    assert hist_asc.status_code == 200
    assert hist_asc.json()["items"][0]["question"] == "First question?"


def test_chat_history_isolation_and_delete(client: TestClient) -> None:
    user1_headers = register_and_get_headers(client, username="user1", email="u1@example.com")
    user2_headers = register_and_get_headers(client, username="user2", email="u2@example.com")

    created = client.post("/chat/ask", json={"question": "User 1 secret"}, headers=user1_headers)
    msg_id = created.json()["id"]

    user2_hist = client.get("/chat/history", headers=user2_headers)
    assert user2_hist.status_code == 200
    assert user2_hist.json()["total"] == 0

    forbidden_del = client.delete(f"/chat/history/{msg_id}", headers=user2_headers)
    assert forbidden_del.status_code == 404

    own_del = client.delete(f"/chat/history/{msg_id}", headers=user1_headers)
    assert own_del.status_code == 204
    assert client.get("/chat/history", headers=user1_headers).json()["total"] == 0


def test_chat_ask_validation_and_ai_error_handling(client: TestClient) -> None:
    headers = register_and_get_headers(client)

    blank = client.post("/chat/ask", json={"question": "   "}, headers=headers)
    assert blank.status_code == 422
    assert blank.json()["error"] == "validation_error"

    client.app.dependency_overrides[get_ai_service] = lambda: FailingAIService()
    failed = client.post("/chat/ask", json={"question": "Will fail"}, headers=headers)
    assert failed.status_code == 502
    assert failed.json()["error"] == "ai_provider_error"
    assert client.get("/chat/history", headers=headers).json()["total"] == 0
