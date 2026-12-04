import time
import yfinance as yf
from fastapi import FastAPI, Request

app = FastAPI()

TROY_OZ_TO_GRAMS = 31.1034768
COIN_SILVER_PURITY = 0.90
ZX_SILVER_GRAMS = 2.4

CACHE_TTL = 600

price_cache = {"last_updated": 0, "silver_oz_usd": 0.0, "zx_usd": 0.0}


def refresh_silver_price():
    now = time.time()

    if now - price_cache["last_updated"] < CACHE_TTL and price_cache["zx_usd"] > 0:
        return

    try:
        silver_oz = float(yf.Ticker("SI=F").fast_info["last_price"])

        pure_silver_per_gram = silver_oz / TROY_OZ_TO_GRAMS

        zx_value_usd = ZX_SILVER_GRAMS * COIN_SILVER_PURITY * pure_silver_per_gram

        price_cache["silver_oz_usd"] = round(silver_oz, 4)
        price_cache["zx_usd"] = round(zx_value_usd, 4)
        price_cache["last_updated"] = now

        print(f"Zolandia Exchange Rate: " f"1 Zx = ${zx_value_usd:.4f}")

    except Exception as e:
        print(f"Silver price update failed: {e}")


def decimal_to_bcd_bytes(value: float) -> tuple[str, str]:
    """
    Encodes USD into 4-digit packed BCD.
    Precision: 0.001 USD.
    Range: 0.000 - 9.999 USD.
    """

    milli_usd = max(0, min(9999, round(value * 1000)))

    digits = f"{milli_usd:04d}"

    high_byte = f"{int(digits[0]):04b}" f"{int(digits[1]):04b}"

    low_byte = f"{int(digits[2]):04b}" f"{int(digits[3]):04b}"

    return high_byte, low_byte


@app.get("/zx-rate")
def get_zx_rate(request: Request):
    refresh_silver_price()

    high_byte, low_byte = decimal_to_bcd_bytes(price_cache["zx_usd"])

    byte_select = request.headers.get("byte")

    if byte_select == "1":
        return {"value": high_byte}

    elif byte_select == "2":
        return {"value": low_byte}

    else:
        return {"value": "00000000"}


@app.get("/rates")
def view_rates():
    refresh_silver_price()
    return price_cache
