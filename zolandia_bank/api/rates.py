"""Currency rate routes."""

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from ..config import STATIC_DIR
from ..rates import decimal_to_bcd_bytes, get_rates_payload, refresh_silver_price, silver_cache

router = APIRouter()


@router.get("/zx-rate", include_in_schema=False)
def get_zx_rate(request: Request):
    """Roblox transmitter endpoint. Preserve the byte header and JSON response shape."""
    refresh_silver_price()
    high_byte, low_byte = decimal_to_bcd_bytes(silver_cache["znx_usd"])
    byte_select = request.headers.get("byte")
    if byte_select == "1":
        return {"value": high_byte}
    if byte_select == "2":
        return {"value": low_byte}
    return {"value": "00000000"}


@router.get("/api/rates", include_in_schema=False)
def rates_data():
    """Rates data used by the interactive public currency page."""
    return get_rates_payload()


@router.get("/rates", include_in_schema=False)
def rates_page():
    """Human-readable currency converter."""
    return FileResponse(STATIC_DIR / "rates.html")
