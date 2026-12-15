"""Vercel Python ASGI entrypoint for the CareLink FastAPI factory."""

from app.main import create_app

app = create_app()
