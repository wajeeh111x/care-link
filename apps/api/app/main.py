"""Application factory and Uvicorn entry point."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import Settings
from app.core.login_limits import LoginLimiter
from app.db.session import build_engine, session_factory
from app.routers.admin_doctors import router as admin_doctors_router
from app.routers.admin_system import router as admin_system_router
from app.routers.appointments import router as appointments_router
from app.routers.auth import router as auth_router
from app.routers.availability import router as availability_router
from app.routers.chat import router as chat_router
from app.routers.communication_settings import router as communication_settings_router
from app.routers.doctors import router as doctors_router
from app.routers.health import router as health_router
from app.routers.medical_models import router as medical_models_router
from app.routers.messaging import router as messaging_router
from app.routers.patient_records import router as patient_records_router
from app.routers.previsit import router as previsit_router
from app.routers.readiness import router as readiness_router
from app.routers.registration import router as registration_router
from app.routers.reports import router as reports_router
from app.routers.reviews import router as reviews_router
from app.routers.soap import router as soap_router
from app.routers.specialties import router as specialties_router
from app.routers.vector_health import router as vector_router
from app.services.indexing_jobs import process_pending_jobs, process_qdrant_job
from app.services.vector_store import build_qdrant_client

database_logger = logging.getLogger("carelink.database")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = (
            build_engine(settings.database_url.get_secret_value())
            if settings.database_url.get_secret_value()
            else None
        )
        app.state.session_factory = session_factory(engine) if engine else None
        client = build_qdrant_client(settings)
        app.state.qdrant_client = client
        worker_task = None

        async def indexing_worker():
            while True:

                def run_batch():
                    if app.state.session_factory is None or client is None:
                        return (0, 0)
                    with app.state.session_factory() as worker_session:
                        return process_pending_jobs(
                            worker_session,
                            lambda job: process_qdrant_job(
                                worker_session, job, client, settings.qdrant_collection
                            ),
                        )

                await asyncio.to_thread(run_batch)
                await asyncio.sleep(settings.indexing_worker_interval)

        if settings.indexing_worker_enabled and client is not None and engine is not None:
            worker_task = asyncio.create_task(indexing_worker())
        try:
            yield
        finally:
            if worker_task is not None:
                worker_task.cancel()
                await asyncio.gather(worker_task, return_exceptions=True)
            if client is not None:
                client.close()
            if engine:
                engine.dispose()

    app = FastAPI(
        lifespan=lifespan,
        title="CareLink API",
        version="0.1.0",
        description="CareLink backend foundations. Synthetic data only.",
        docs_url="/docs",
        redoc_url=None,
    )

    @app.exception_handler(SQLAlchemyError)
    async def handle_database_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        # Driver exception text may contain connection parameters. Log only the
        # exception class and return a generic error; never emit exc or traceback.
        database_logger.error("Database request failed (%s)", type(exc).__name__)
        return JSONResponse(status_code=503, content={"detail": "Database unavailable"})

    app.state.settings = settings
    app.state.login_limiter = LoginLimiter()
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Accept", "Content-Type", "Authorization"],
    )
    for router in (
        health_router,
        readiness_router,
        vector_router,
        registration_router,
        auth_router,
        availability_router,
        appointments_router,
        doctors_router,
        specialties_router,
        admin_doctors_router,
        patient_records_router,
        chat_router,
        medical_models_router,
        messaging_router,
        communication_settings_router,
        previsit_router,
        soap_router,
        reports_router,
        reviews_router,
        admin_system_router,
    ):
        app.include_router(router, prefix="/api/v1")
    return app
