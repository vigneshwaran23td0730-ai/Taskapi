from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app


def test_postgres_url_normalization() -> None:
    s1 = Settings(database_url="postgres://user:pass@db.example.com:5432/mydb")
    assert s1.database_url == "postgresql+psycopg://user:pass@db.example.com:5432/mydb"

    s2 = Settings(database_url="postgresql://user:pass@db.example.com:5432/mydb")
    assert s2.database_url == "postgresql+psycopg://user:pass@db.example.com:5432/mydb"


def test_serve_frontend_spa_root(tmp_path: Path, monkeypatch) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    (assets / "app.js").write_text("console.log('ok');", encoding="utf-8")
    (tmp_path / "index.html").write_text("<html><body>Mini AI</body></html>", encoding="utf-8")

    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.setenv("SERVE_FRONTEND", "true")
    monkeypatch.setenv("FRONTEND_DIST_DIR", str(tmp_path))
    get_settings.cache_clear()
    try:
        app = create_app()
        with TestClient(app) as client:
            home = client.get("/")
            assert home.status_code == 200
            assert "Mini AI" in home.text

            asset = client.get("/assets/app.js")
            assert asset.status_code == 200
            assert "console.log" in asset.text

            docs = client.get("/docs")
            assert docs.status_code == 200
    finally:
        get_settings.cache_clear()
