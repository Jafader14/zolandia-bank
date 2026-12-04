import time
import yfinance as yf
from fastapi import FastAPI, Request

app = FastAPI()

TROY_OZ_TO_GRAMS = 31.1034768
COIN_SILVER_PURITY = 0.90  # 90% pure coin silver
ZX_SILVER_GRAMS = 2.35  # 1 Zx = 2.35g of coin silver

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
        print(
            f"Zolandia USD Exchange Rate Updated: 1 Zx = ${price_cache['zx_usd']} USD"
        )
    except Exception as e:
        print(f"Error fetching silver price: {e}")


def decimal_to_bcd_bytes(value: float) -> tuple[str, str]:
    """Converts USD value (×100 cents, 0000–9999) into two 8-bit BCD strings."""
    cents = max(0, min(9999, round(value * 100)))

    d_thousands = (cents // 1000) % 10
    d_hundreds = (cents // 100) % 10
    d_tens = (cents // 10) % 10
    d_ones = cents % 10

    high_byte = f"{d_thousands:04b}{d_hundreds:04b}"
    low_byte = f"{d_tens:04b}{d_ones:04b}"
    return high_byte, low_byte


@app.get("/zx-rate")
def get_zx_rate(request: Request):
    refresh_silver_price()
    high_byte, low_byte = decimal_to_bcd_bytes(price_cache["zx_usd"])

    byte_select = request.headers.get("byte")
    if byte_select == "0":
        return {"value": high_byte}
    elif byte_select == "1":
        return {"value": low_byte}
    else:
        return {"value": "00000000"}


@app.get("/rates")
def view_rates():
    refresh_silver_price()
    return price_cache
