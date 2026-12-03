from fastapi.testclient import TestClient

from tests.conftest import register_and_get_headers


def test_get_current_user_profile(client: TestClient) -> None:
    headers = register_and_get_headers(client)

    profile = client.get("/users/me", headers=headers)
    assert profile.status_code == 200
    data = profile.json()
    assert data["username"] == "alex_dev"
    assert data["email"] == "alex@example.com"
    assert data["total_chats"] == 0

    client.post("/chat/ask", json={"question": "What is FastAPI?"}, headers=headers)
    updated = client.get("/users/me", headers=headers)
    assert updated.status_code == 200
    assert updated.json()["total_chats"] == 1


def test_users_me_requires_valid_jwt(client: TestClient) -> None:
    no_auth = client.get("/users/me")
    assert no_auth.status_code == 401

    bad_auth = client.get("/users/me", headers={"Authorization": "Bearer invalid.jwt.token"})
    assert bad_auth.status_code == 401
