from contextlib import asynccontextmanager
import logging
from pathlib import Path

from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.database import check_db_connection, init_db
from app.exceptions import register_exception_handlers
from app.routers import auth, chat, users
from app.schemas import HealthResponse
from app.services.ai_service import AIService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Mini AI Assistant Backend built with Python, FastAPI, JWT authentication, "
            "and PostgreSQL persistence. Use `/auth/register` or `/auth/login` to obtain "
            "a JWT bearer token, then click **Authorize** to test protected endpoints."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.get_cors_origin_list(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(auth.router)
    app.include_router(users.router)
    app.include_router(chat.router)

    dist_dir = Path(settings.frontend_dist_dir)
    index_html = dist_dir / "index.html"
    assets_dir = dist_dir / "assets"
    serve_spa = settings.serve_frontend and index_html.is_file()

    if serve_spa and assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="frontend-assets")

    @app.get("/", tags=["System"], summary="API Root or Frontend SPA")
    def root():
        if serve_spa:
            return FileResponse(str(index_html))
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "health": "/health",
        }

    @app.get(
        "/health",
        response_model=HealthResponse,
        tags=["System"],
        summary="Health check",
    )
    def health_check() -> JSONResponse:
        db_ok = check_db_connection()
        try:
            active_provider = AIService(settings).resolve_provider()
        except Exception:
            active_provider = "unconfigured"

        payload = HealthResponse(
            status="healthy" if db_ok else "degraded",
            database="connected" if db_ok else "disconnected",
            ai_provider=active_provider,
            version=settings.app_version,
        )
        http_status = status.HTTP_200_OK if db_ok else status.HTTP_503_SERVICE_UNAVAILABLE
        return JSONResponse(status_code=http_status, content=payload.model_dump())

    return app


app = create_app()
