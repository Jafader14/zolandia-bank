"""Website page routes."""

from fastapi import APIRouter
from fastapi.responses import FileResponse, RedirectResponse

from ..config import STATIC_DIR

router = APIRouter()


@router.get("/", include_in_schema=False)
def home_page():
    return RedirectResponse("/rates", status_code=302)


@router.get("/register", include_in_schema=False)
def register_page():
    return FileResponse(STATIC_DIR / "register.html")


@router.get("/login", include_in_schema=False)
def login_page():
    return FileResponse(STATIC_DIR / "login.html")


@router.get("/dashboard", include_in_schema=False)
def dashboard_page():
    return FileResponse(STATIC_DIR / "dashboard.html")
