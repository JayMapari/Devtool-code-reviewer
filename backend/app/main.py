from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app import models  # noqa: F401 — register tables before create_all.
from app.api import router as api_router
from app.auth import router as auth_router
from app.config import get_settings
from app.database import Base, engine
from app.webhooks import router as webhook_router

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title="DevTools & Code AI — Python PR Reviewer", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    SessionMiddleware,
    secret_key=settings.session_secret,
    https_only=settings.app_env == "production",
    same_site="lax",
    session_cookie="reviewer_session",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["*"],
)
app.include_router(webhook_router)
app.include_router(auth_router)
app.include_router(api_router)


@app.get("/health")
def health():
    return {"status": "ok"}
