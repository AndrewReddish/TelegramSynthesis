import os
from pathlib import Path

CHANNEL = os.getenv("TG_CHANNEL", "Analityka_Kush")
BASE_URL = f"https://t.me/s/{CHANNEL}"

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-20250514")

LOOKBACK_DAYS = int(os.getenv("LOOKBACK_DAYS", "30"))

OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "output"))

REQUEST_DELAY = float(os.getenv("REQUEST_DELAY", "1.5"))
MAX_RETRIES = 3

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/125.0.0.0 Safari/537.36"
)
