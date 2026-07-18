"""Cau hinh chung: load .env, cac duong dan goc."""
from pathlib import Path

from dotenv import load_dotenv
import os

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

# LLM provider: uu tien OpenAI neu co key, khong thi dung Gemini
# (Gemini goi qua endpoint OpenAI-compatible nen agent dung chung 1 SDK)
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

if OPENAI_API_KEY:
    LLM_API_KEY = OPENAI_API_KEY
    LLM_BASE_URL = None  # mac dinh api.openai.com
    LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o")
else:
    LLM_API_KEY = GEMINI_API_KEY
    LLM_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
    LLM_MODEL = os.getenv("LLM_MODEL", "gemini-2.5-flash")

DATA_DIR = ROOT / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "datalake.duckdb"

DATA_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)
