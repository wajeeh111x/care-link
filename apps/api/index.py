"""Native Vercel FastAPI entrypoint."""

from app.main import create_app

app = create_app()
