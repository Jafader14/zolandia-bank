"""Shared configuration for the Zolandia Bank service."""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = PROJECT_ROOT / "static"
SILVER_CACHE_TTL_SECONDS = 600
FX_CACHE_TTL_SECONDS = 3600
FX_BASE_URL = "https://open.er-api.com/v6/latest/USD"
FX_CURRENCIES = ("AUD", "GBP", "EUR", "CAD", "NZD", "JPY", "CHF")
