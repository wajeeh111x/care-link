"""Application factory and Uvicorn entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings
from app.core.login_limits import LoginLimiter
from app.db.session import build_engine, session_factory
from app.routers.admin_doctors import router as admin_doctors_router
from app.routers.auth import router as auth_router
from app.routers.doctors import router as doctors_router
from app.routers.health import router as health_router
from app.routers.readiness import router as readiness_router
from app.routers.registration import router as registration_router
from app.routers.vector_health import router as vector_router
from app.services.vector_store import build_qdrant_client


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # PostgreSQL initialization
        url = settings.database_url.get_secret_value()
        engine = build_engine(url) if url else None

        app.state.session_factory = session_factory(engine) if engine else None

        # Qdrant initialization
        qdrant_client = None

        try:
            qdrant_client = build_qdrant_client(settings)
            app.state.qdrant_client = qdrant_client

            yield

        finally:
            # Close Qdrant and PostgreSQL connections
            try:
                if qdrant_client is not None:
                    qdrant_client.close()
            finally:
                if engine is not None:
                    engine.dispose()

    application = FastAPI(
        lifespan=lifespan,
        title="CareLink API",
        version="0.1.0",
        description="CareLink backend foundations. Synthetic data only.",
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
    )

    # CORS configuration
    application.state.settings = settings
    application.state.login_limiter = LoginLimiter()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH"],
        allow_headers=["Accept", "Content-Type", "Authorization"],
    )

    # API routes
    application.include_router(health_router, prefix="/api/v1")

    application.include_router(readiness_router, prefix="/api/v1")

    application.include_router(vector_router, prefix="/api/v1")
    application.include_router(registration_router, prefix="/api/v1")
    application.include_router(auth_router, prefix="/api/v1")
    application.include_router(doctors_router, prefix="/api/v1")
    application.include_router(admin_doctors_router, prefix="/api/v1")

    return application
