# Finance Server

Small FastAPI service for ingesting extracted bank transactions, categorizing them, storing them in SQLite, and returning summaries.

## Setup

Create and activate a virtual environment from the project root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The virtual environment lives in `.venv/`, which is ignored by Git and can be recreated from `requirements.txt`.

## Configuration

Copy `.env.example` to `.env` if you want local overrides. The app reads these environment variables:

```txt
FINANCE_BASE_DIR
FINANCE_DB_PATH
FINANCE_CATEGORIES_PATH
FINANCE_RULES_CACHE_PATH
OLLAMA_HOST
OLLAMA_UPSTREAM
OLLAMA_MODEL
OLLAMA_TIMEOUT
SERVER_HOST
SERVER_PORT
```

Defaults are set in `config.py`, so the service can run without a `.env` file.

## Run

Start the finance API:

```powershell
python main.py
```

Or run through uvicorn:

```powershell
uvicorn main:app --host 0.0.0.0 --port 8000
```

Health check:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
```

## API

Category summaries are separated by transaction direction:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/summary/category?direction=expense"
Invoke-RestMethod "http://127.0.0.1:8000/summary/category?direction=income"
```

Valid `direction` values are `expense` and `income`. The default is `expense`.

## Ollama Proxy

By default, `OLLAMA_HOST` points directly to `http://127.0.0.1:11500`.

`ollama_proxy.py` is optional. It forwards requests from port `9001` to `OLLAMA_UPSTREAM`, which defaults to `http://127.0.0.1:11500`.

Run it separately when LLM categorization should be available:

```powershell
python ollama_proxy.py
```

If the proxy or Ollama is unavailable, uncategorized merchants fall back to `Uncategorized`.

## Notes

- `finance.db` is runtime data and is ignored by Git.
- `rules_cache.json` is generated on demand by the category mapper and is ignored by Git.
- `categories.json` is source data and should be tracked.
