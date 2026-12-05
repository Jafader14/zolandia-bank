"""Silver-backed ZNX pricing and cached foreign-exchange rates."""

import json
import math
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from urllib.error import URLError
from urllib.request import Request as URLRequest, urlopen

import yfinance as yf

from .config import FX_BASE_URL, FX_CACHE_TTL_SECONDS, FX_CURRENCIES, SILVER_CACHE_TTL_SECONDS

TROY_OZ_TO_GRAMS = 31.1034768
COIN_SILVER_PURITY = 0.90
ZNX_SILVER_GRAMS = 2.4

silver_cache = {"last_updated": 0.0, "silver_oz_usd": 0.0, "znx_usd": 0.0}
fx_cache = {"last_updated": 0.0, "usd_rates": {}, "provider_updated": None}


def refresh_silver_price() -> None:
    """Refresh silver market data while retaining the last successful value on failure."""
    now = time.time()
    if now - silver_cache["last_updated"] < SILVER_CACHE_TTL_SECONDS and silver_cache["znx_usd"] > 0:
        return
    try:
        silver_oz = float(yf.Ticker("SI=F").fast_info["last_price"])
        if not math.isfinite(silver_oz) or silver_oz <= 0:
            raise ValueError("Invalid silver price returned by market data provider")
        znx_usd = ZNX_SILVER_GRAMS * COIN_SILVER_PURITY * silver_oz / TROY_OZ_TO_GRAMS
        silver_cache.update({
            "silver_oz_usd": round(silver_oz, 4),
            "znx_usd": round(znx_usd, 4),
            "last_updated": now,
        })
    except Exception as error:
        print(f"Silver price update failed: {error}")


def refresh_fx_rates() -> None:
    """Fetch and cache USD conversion rates; retain stale values during provider outages."""
    now = time.time()
    if now - fx_cache["last_updated"] < FX_CACHE_TTL_SECONDS and fx_cache["usd_rates"]:
        return
    request = URLRequest(FX_BASE_URL, headers={"User-Agent": "ZolandiaBank/1.0"})
    try:
        with urlopen(request, timeout=5) as response:
            payload = json.loads(response.read().decode("utf-8"))
        rates = payload.get("rates", {})
        valid_rates = {
            code: float(rates[code])
            for code in FX_CURRENCIES
            if code in rates and math.isfinite(float(rates[code])) and float(rates[code]) > 0
        }
        if not valid_rates:
            raise ValueError("No usable exchange rates returned")
        fx_cache.update({
            "usd_rates": valid_rates,
            "provider_updated": payload.get("time_last_update_utc"),
            "last_updated": now,
        })
    except (URLError, TimeoutError, ValueError, TypeError, KeyError, json.JSONDecodeError) as error:
        print(f"Foreign exchange rate update failed: {error}")


def get_rates_payload() -> dict:
    refresh_silver_price()
    refresh_fx_rates()
    znx_usd = silver_cache["znx_usd"]
    conversions = {"USD": znx_usd}
    conversions.update({
        code: round(znx_usd * rate, 6)
        for code, rate in fx_cache["usd_rates"].items()
    })
    return {
        "currency": "ZNX",
        "znx_usd": znx_usd,
        "silver_oz_usd": silver_cache["silver_oz_usd"],
        "silver_updated_at": _iso_timestamp(silver_cache["last_updated"]),
        "fx_updated_at": fx_cache["provider_updated"],
        "fx_stale": bool(fx_cache["usd_rates"])
        and time.time() - fx_cache["last_updated"] >= FX_CACHE_TTL_SECONDS,
        "rates": conversions,
    }


def _iso_timestamp(timestamp: float) -> str | None:
    if not timestamp:
        return None
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()


def decimal_to_bcd_bytes(value: float) -> tuple[str, str]:
    """Encode a USD value as the two existing packed-BCD millidollar bytes."""
    try:
        if not math.isfinite(value):
            raise ValueError("BCD value must be finite")
        millidollars = Decimal(str(value)).scaleb(3).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        integer = int(max(Decimal("0"), min(Decimal("9999"), millidollars)))
    except (InvalidOperation, OverflowError, ValueError):
        integer = 0
    digits = f"{integer:04d}"
    bcd = "".join(f"{int(digit):04b}" for digit in digits)
    return bcd[:8], bcd[8:]
