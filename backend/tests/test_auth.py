from fastapi.testclient import TestClient


def test_register_success(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={
            "username": "vignesh_ai",
            "email": "Vignesh@Example.com",
            "full_name": "Vigneshwaran",
            "password": "Password123!",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["token_type"] == "bearer"
    assert data["access_token"]
    assert data["user"]["email"] == "vignesh@example.com"
    assert data["user"]["username"] == "vignesh_ai"
    assert "hashed_password" not in data["user"]


def test_register_duplicate_email_and_username(client: TestClient) -> None:
    payload = {
        "username": "user_one",
        "email": "one@example.com",
        "password": "Password123!",
    }
    assert client.post("/auth/register", json=payload).status_code == 201

    dup_email = client.post(
        "/auth/register",
        json={"username": "user_two", "email": "one@example.com", "password": "Password123!"},
    )
    assert dup_email.status_code == 409
    assert dup_email.json()["error"] == "http_error"

    dup_user = client.post(
        "/auth/register",
        json={"username": "user_one", "email": "two@example.com", "password": "Password123!"},
    )
    assert dup_user.status_code == 409


def test_register_validation_error(client: TestClient) -> None:
    response = client.post(
        "/auth/register",
        json={"username": "ab", "email": "not-an-email", "password": "123"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "validation_error"
    assert len(body["details"]) >= 3


def test_login_success_and_failures(client: TestClient) -> None:
    client.post(
        "/auth/register",
        json={"username": "login_user", "email": "login@example.com", "password": "Password123!"},
    )

    ok = client.post(
        "/auth/login",
        json={"email": "login@example.com", "password": "Password123!"},
    )
    assert ok.status_code == 200
    assert ok.json()["access_token"]

    bad_pw = client.post(
        "/auth/login",
        json={"email": "login@example.com", "password": "WrongPassword!"},
    )
    assert bad_pw.status_code == 401

    missing_user = client.post(
        "/auth/login",
        json={"email": "nobody@example.com", "password": "Password123!"},
    )
    assert missing_user.status_code == 401
