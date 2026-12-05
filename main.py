"""FastAPI entry point for the Zolandia National Bank website."""

import logging
import os
import secrets

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.sessions import SessionMiddleware

from zolandia_bank.api.accounts import router as accounts_router
from zolandia_bank.api.auth import router as auth_router
from zolandia_bank.api.pages import router as pages_router
from zolandia_bank.api.rates import router as rates_router
from zolandia_bank.config import STATIC_DIR

logger = logging.getLogger(__name__)
session_secret = os.getenv("SESSION_SECRET")
if not session_secret:
    logger.warning("SESSION_SECRET is not set; sessions will be invalidated when the app restarts.")
    session_secret = secrets.token_urlsafe(48)

app = FastAPI(title="Zolandia National Bank", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    SessionMiddleware,
    secret_key=session_secret,
    session_cookie="znb_session",
    max_age=12 * 60 * 60,
    same_site="lax",
    https_only=os.getenv("RENDER", "").lower() == "true" or os.getenv("COOKIE_SECURE", "").lower() == "true",
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.include_router(rates_router)
app.include_router(pages_router)
app.include_router(auth_router)
app.include_router(accounts_router)


@app.middleware("http")
async def protect_response_headers(request, call_next):
    response = await call_next(request)
    # Keep the established Roblox transmitter endpoint's headers unchanged.
    if request.url.path != "/zx-rate":
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-Frame-Options"] = "DENY"
    return response
