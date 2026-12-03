from collections.abc import Generator
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("AI_PROVIDER", "mock")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-pytest-only-32-chars")

from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.ai_service import AIResult, AIService, get_ai_service  # noqa: E402


class FakeAIService(AIService):
    async def ask(
        self,
        question: str,
        history: list[tuple[str, str]] | None = None,
        **kwargs,
    ) -> AIResult:
        return AIResult(
            answer=f"Mocked AI response for: {question}",
            provider="openai",
            model_used="gpt-4o-mini",
        )


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_ai_service] = lambda: FakeAIService()

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


def register_and_get_headers(
    client: TestClient,
    username: str = "alex_dev",
    email: str = "alex@example.com",
    password: str = "StrongPass123!",
) -> dict[str, str]:
    resp = client.post(
        "/auth/register",
        json={
            "username": username,
            "email": email,
            "full_name": "Alex Developer",
            "password": password,
        },
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
