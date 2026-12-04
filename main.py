import math
import time
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

import yfinance as yf
from fastapi import FastAPI, Request

app = FastAPI()

TROY_OZ_TO_GRAMS = 31.1034768
COIN_SILVER_PURITY = 0.90
ZX_SILVER_GRAMS = 2.4

CACHE_TTL_SECONDS = 600

# Cache avoids making a network request for every exchange-rate request.
price_cache = {"last_updated": 0.0, "silver_oz_usd": 0.0, "zx_usd": 0.0}


def refresh_silver_price() -> None:
    """Refresh the cached silver and Zx prices when the cache has expired."""
    now = time.time()

    if (
        now - price_cache["last_updated"] < CACHE_TTL_SECONDS
        and price_cache["zx_usd"] > 0
    ):
        return

    try:
        silver_oz = float(yf.Ticker("SI=F").fast_info["last_price"])
        if not math.isfinite(silver_oz) or silver_oz <= 0:
            raise ValueError("Invalid silver price returned by market data provider")

        pure_silver_per_gram = silver_oz / TROY_OZ_TO_GRAMS
        zx_value_usd = ZX_SILVER_GRAMS * COIN_SILVER_PURITY * pure_silver_per_gram

        price_cache["silver_oz_usd"] = round(silver_oz, 4)
        price_cache["zx_usd"] = round(zx_value_usd, 4)
        price_cache["last_updated"] = now

        print(f"Zolandia Exchange Rate: 1 Zx = ${zx_value_usd:.4f}")

    except Exception as error:
        # Preserve the last known good value so clients are not given zeroes.
        print(f"Silver price update failed: {error}")


def decimal_to_bcd_bytes(value: float) -> tuple[str, str]:
    """
    Encode a USD value as two packed-BCD bytes representing millidollars.

    For example, 2.997 becomes 2997, then "0010 1001" and "1001 0111".
    """
    try:
        if not math.isfinite(value):
            raise ValueError("BCD value must be finite")

        # HALF_UP avoids Python's binary floating-point and bankers-rounding surprises.
        millidollars = (
            Decimal(str(value)).scaleb(3).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        )
        integer = int(max(Decimal("0"), min(Decimal("9999"), millidollars)))
    except (InvalidOperation, OverflowError, ValueError):
        integer = 0

    # Four decimal digits become four 4-bit BCD nibbles.
    digits = f"{integer:04d}"
    bcd = "".join(f"{int(digit):04b}" for digit in digits)

    return bcd[:8], bcd[8:]


@app.get("/zx-rate")
def get_zx_rate(request: Request):
    """Return either BCD byte 1 (first two digits) or byte 2 (last two)."""
    refresh_silver_price()

    high_byte, low_byte = decimal_to_bcd_bytes(price_cache["zx_usd"])
    byte_select = request.headers.get("byte")

    if byte_select == "1":
        return {"value": high_byte}
    if byte_select == "2":
        return {"value": low_byte}
    return {"value": "00000000"}


@app.get("/rates")
def view_rates():
    """Return the raw silver price and calculated Zx value."""
    refresh_silver_price()
    return price_cache
