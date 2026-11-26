"""All settings come from the .env file (never commit it)."""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


def _path(name: str, default: str) -> Path:
    p = Path(os.getenv(name, default))
    return p if p.is_absolute() else BASE_DIR / p


# Gemini – main model + backup model (the backup can use a second API key)
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
GEMINI_BACKUP_API_KEY = os.getenv("GEMINI_BACKUP_API_KEY", "") or GEMINI_API_KEY
GEMINI_BACKUP_MODEL = os.getenv("GEMINI_BACKUP_MODEL", "gemini-3.7-flash")

# Excel files
KNOWLEDGE_FILE = _path("KNOWLEDGE_FILE", "data/Coretech_Knowledge.xlsx")
RESULTS_FILE = _path("RESULTS_FILE", "data/tender_results.xlsx")

# Telegram (optional – leave empty to skip)
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

TIMEZONE = os.getenv("TIMEZONE", "Asia/Hebron")
MAX_PDF_MB = float(os.getenv("MAX_PDF_MB", "15"))
