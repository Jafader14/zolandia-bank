import time
import yfinance as yf
from fastapi import FastAPI, Request

app = FastAPI()

TROY_OZ_TO_GRAMS = 31.1034768
COIN_SILVER_PURITY = 0.90  # 90% pure coin silver
ZX_SILVER_GRAMS = 2.34  # 1 Zx = 2.34g of coin silver

# Cache prices for 10 minutes (600s) so both byte requests get the exact same value
CACHE_TTL = 600
price_cache = {
    "last_updated": 0,
    "silver_oz_usd": 0.0,
    "gold_oz_usd": 0.0,
    "zx_usd": 0.0,
}


def refresh_metal_prices():
    now = time.time()
    if now - price_cache["last_updated"] < CACHE_TTL and price_cache["zx_usd"] > 0:
        return

    try:
        silver_oz = float(yf.Ticker("SI=F").fast_info["last_price"])
        gold_oz = float(yf.Ticker("GC=F").fast_info["last_price"])

        # Value of 2.34g of 90% coin silver in USD
        pure_silver_per_gram = silver_oz / TROY_OZ_TO_GRAMS
        zx_value_usd = ZX_SILVER_GRAMS * COIN_SILVER_PURITY * pure_silver_per_gram

        price_cache["silver_oz_usd"] = round(silver_oz, 4)
        price_cache["gold_oz_usd"] = round(gold_oz, 2)
        price_cache["zx_usd"] = round(zx_value_usd, 4)
        price_cache["last_updated"] = now
        print(f"Zolandia Rate Updated: 1 Zx = ${price_cache['zx_usd']} USD")
    except Exception as e:
        print(f"Error fetching metal prices: {e}")


def decimal_to_16bit_bytes(value: float) -> tuple[str, str]:
    # Scales USD by 100 (cents) into a 16-bit integer (0000 to 65535 -> $0.00 to $655.35)
    scaled_int = max(0, min(65535, round(value * 100)))
    bits_16 = f"{scaled_int:016b}"
    return bits_16[:8], bits_16[8:]


@app.get("/zx-rate")
def get_zx_rate(request: Request):
    refresh_metal_prices()
    high_byte, low_byte = decimal_to_16bit_bytes(price_cache["zx_usd"])

    byte_select = request.headers.get("byte")
    if byte_select == "0":
        return {"value": high_byte}
    elif byte_select == "1":
        return {"value": low_byte}
    else:
        return {"value": "00000000"}


@app.get("/rates")
def view_all_rates():
    """Check live Zx, silver, and gold rates in your browser."""
    refresh_metal_prices()
    return price_cache
