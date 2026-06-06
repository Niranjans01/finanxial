import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None

if load_dotenv:
    load_dotenv(override=True)

BASE_DIR = Path(os.getenv("FINANCE_BASE_DIR", Path(__file__).resolve().parent))

DB_PATH = os.getenv("FINANCE_DB_PATH", str(BASE_DIR / "finance.db"))
CATEGORIES_PATH = os.getenv("FINANCE_CATEGORIES_PATH", str(BASE_DIR / "categories.json"))
RULES_CACHE_PATH = os.getenv("FINANCE_RULES_CACHE_PATH", str(BASE_DIR / "rules_cache.json"))

OLLAMA_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11500").strip().rstrip("/")
if "://" not in OLLAMA_HOST:
    OLLAMA_HOST = f"http://{OLLAMA_HOST}"
if OLLAMA_HOST.startswith("http://0.0.0.0:"):
    OLLAMA_HOST = OLLAMA_HOST.replace("http://0.0.0.0:", "http://127.0.0.1:", 1)
elif OLLAMA_HOST.startswith("https://0.0.0.0:"):
    OLLAMA_HOST = OLLAMA_HOST.replace("https://0.0.0.0:", "https://127.0.0.1:", 1)
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "phi3:mini")
OLLAMA_TIMEOUT = int(os.getenv("OLLAMA_TIMEOUT", "30"))

SERVER_HOST = os.getenv("SERVER_HOST", "0.0.0.0")
SERVER_PORT = int(os.getenv("SERVER_PORT", "8000"))
