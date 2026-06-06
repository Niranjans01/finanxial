# Local Personal Finance Tool — Build Tutorial

**M1 Mac (client) · Windows PC (server) · phi3:mini · Fully offline**

---

## What you are building

A fully offline personal finance desktop app split across two machines on your home network.

| Machine | Role | Runs |
|---|---|---|
| M1 Mac | Client | PyQt6 UI, file ingestion, OCR, chart rendering |
| Windows PC | Server | FastAPI, field extraction, SQLite, Ollama + phi3:mini |

Nothing leaves your home network. No API keys. No subscriptions. No cloud.

---

## Architecture overview

```
M1 Mac (client)                          Windows PC (server :8000)
─────────────────────────────────────    ──────────────────────────────────────
PyQt6 UI
  └── Ingestion router
        ├── pdfplumber  (PDF)
        ├── Tesseract   (image)            FastAPI
        └── pandas      (CSV)    ──────►    ├── Field extractor + hasher
                                            ├── Category mapper
              ◄── JSON response ───────────  │     ├── rules_cache.json
                                            │     ├── categories.json
matplotlib charts (rendered locally)        │     └── Ollama proxy :9001 -> Ollama :11500 (phi3:mini)
                                            └── SQLite (finance.db)
```

**Data flow:**
1. User uploads a file on the Mac
2. Mac extracts raw text locally (OCR / pdfplumber / CSV parse)
3. Mac POSTs raw text to the Windows PC FastAPI server
4. Server runs field extraction, hashing, category mapping, dupe check, and DB insert
5. Server returns structured JSON
6. Mac renders charts and tables from the JSON response

---

## Project structure

```
── Windows PC ─────────────────────────────────────────────────────
server/
├── main.py               # FastAPI entry point
├── config.py             # paths, Ollama host
├── categories.json       # keyword → category (user-editable)
├── extraction/
│   ├── field_extractor.py
│   ├── hasher.py
│   └── category_mapper.py
└── db/
    └── database.py

── M1 Mac ─────────────────────────────────────────────────────────
client/
├── main.py               # app entry point
├── config.py             # server URL
├── ingestion/
│   ├── router.py
│   ├── pdf_extractor.py
│   ├── image_extractor.py
│   └── csv_extractor.py
├── api/
│   └── client.py         # HTTP calls to Windows server
├── visualization/
│   └── charts.py
└── ui/
    └── main_window.py
```

---

## Phase 0 — Prerequisites

Complete this phase before writing any application code.

---

### Step 0.1 — Windows PC: Install Ollama

Download and run the Windows installer from https://ollama.com. Then verify in PowerShell:

```powershell
ollama --version
# Should print: ollama version 0.x.x
```

---

### Step 0.2 — Windows PC: Pull phi3:mini

```powershell
# Default Q4 — fast, good quality for categorization
ollama pull phi3:mini

# Optional: Q8 for better accuracy (~3.8 GB, still fits in 8 GB RAM)
ollama pull phi3:3.8b-mini-instruct-q8_0
```

> **Tip:** Pull both and test on a few ambiguous merchants like `AMAZON`, `APPLE`, `BP`.
> Pick whichever gives more accurate categories for your spending patterns.

---

### Step 0.3 — Windows PC: Verify Ollama locally

Keep Ollama local on the Windows PC. First verify it responds locally:

```powershell
curl http://127.0.0.1:11500/api/tags
# Should return JSON listing phi3:mini
```

Do not expose Ollama directly on `11500`. This tutorial uses a small Python proxy on `9001` instead, because that proved more reliable across Windows firewall and local-network setups.

---

### Step 0.4 — Windows PC: Install Python and dependencies

```powershell
# Install Python 3.11+ from https://python.org if not already installed
python --version

# Create a virtual environment
python -m venv C:\financeserver-env
C:\financeserver-env\Scripts\activate

# Install server and proxy dependencies
pip install fastapi uvicorn pydantic dateparser requests httpx
```

---

### Step 0.5 — Windows PC: Create the Ollama proxy

Create the project folder if it does not exist yet:

```powershell
New-Item -ItemType Directory -Force C:\financeserver
```

Create `C:\financeserver\ollama_proxy.py`:

```python
from fastapi import FastAPI, Request, Response
import httpx
import uvicorn

app = FastAPI(title="Ollama Proxy")
OLLAMA = "http://127.0.0.1:11500"


@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(path: str, request: Request):
    body = await request.body()
    headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in {"host", "content-length"}
    }

    async with httpx.AsyncClient(timeout=None) as client:
        resp = await client.request(
            request.method,
            f"{OLLAMA}/{path}",
            content=body,
            headers=headers,
            params=request.query_params,
        )

    return Response(
        content=resp.content,
        status_code=resp.status_code,
        media_type=resp.headers.get("content-type"),
    )


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=9001)
```

Start the proxy:

```powershell
cd C:\financeserver
C:\financeserver-env\Scripts\activate
python ollama_proxy.py
```

Leave this window open while using the finance app.

---

### Step 0.6 — Windows PC: Allow the proxy through Windows Firewall

Run PowerShell as Administrator:

```powershell
New-NetFirewallRule -DisplayName "Ollama Proxy 9001 TCP" -Direction Inbound -Protocol TCP -LocalPort 9001 -Action Allow -Profile Any
```

The Mac talks to the Windows PC through the proxy port `9001`; the proxy talks to local Ollama on `127.0.0.1:11500`.

---

### Step 0.7 — Windows PC: Find your local IP

```powershell
ipconfig
# Look for: IPv4 Address . . . . . . : 192.168.x.x
# Write this down — you will use it in the Mac client config
```

---

### Step 0.8 — M1 Mac: Install system dependencies

```bash
# Install Homebrew if not already installed
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Tesseract OCR binary
brew install tesseract

# Verify
tesseract --version
```

---

### Step 0.9 — M1 Mac: Create Python environment

```bash
python3 -m venv ~/.financeapp-env
source ~/.financeapp-env/bin/activate

pip install pdfplumber pytesseract Pillow python-magic pyqt6 matplotlib requests

# Verify
python -c "import pdfplumber, pytesseract, PyQt6, matplotlib; print('All good')"
```

---

### Step 0.10 — Verify cross-machine connectivity

With Ollama and `ollama_proxy.py` running on the Windows PC, test from the Mac:

```bash
# Replace 192.168.1.x with your Windows PC IP
curl http://192.168.1.x:9001/api/tags
# Should return JSON listing phi3:mini
```

If this times out: check `ollama_proxy.py` is running, Windows Firewall allows port `9001`, and both computers are on the same local network.

---

## Phase 1 — Windows PC: Server scaffold

---

### Step 1.1 — Create the server project

```powershell
New-Item -ItemType Directory -Force C:\financeserver
cd C:\financeserver
New-Item -ItemType Directory -Force extraction, db
New-Item extraction\__init__.py, db\__init__.py -ItemType File
New-Item extraction\field_extractor.py, extraction\hasher.py, extraction\category_mapper.py -ItemType File
New-Item db\database.py, main.py, config.py -ItemType File
```

---

### Step 1.2 — Server config.py

```python
# server/config.py
import os

BASE_DIR         = os.path.dirname(os.path.abspath(__file__))
DB_PATH          = os.path.join(BASE_DIR, "finance.db")
CATEGORIES_PATH  = os.path.join(BASE_DIR, "categories.json")
RULES_CACHE_PATH = os.path.join(BASE_DIR, "rules_cache.json")

OLLAMA_HOST    = "http://127.0.0.1:9001"   # Local proxy to Ollama
OLLAMA_MODEL   = "phi3:mini"               # or phi3:3.8b-mini-instruct-q8_0
OLLAMA_TIMEOUT = 30                        # seconds per LLM request

SERVER_HOST    = "0.0.0.0"
SERVER_PORT    = 8000
```

---

### Step 1.3 — Create categories.json

Create this file at `C:\financeserver\categories.json`. Edit it at any time — changes take effect immediately without restarting the server.

```json
{
  "Rent":          ["rent", "landlord", "letting", "property"],
  "Groceries":     ["tesco", "sainsbury", "asda", "waitrose", "aldi", "lidl", "morrisons", "ocado", "coop"],
  "Eating out":    ["deliveroo", "just eat", "uber eats", "mcdonalds", "kfc", "costa", "starbucks", "nandos", "greggs"],
  "Transport":     ["tfl", "trainline", "national rail", "uber", "bolt", "bus", "oyster", "avanti", "gwr"],
  "Utilities":     ["british gas", "edf", "octopus", "thames water", "bt ", "sky ", "virgin media", "bulb"],
  "Subscriptions": ["netflix", "spotify", "apple", "amazon prime", "disney", "youtube", "adobe"],
  "Healthcare":    ["boots", "lloyds pharmacy", "gp ", "nhs", "dentist", "optician", "pharmacy"],
  "Shopping":      ["amazon", "amzn", "amzn mktp", "ebay", "asos", "next", "primark", "argos", "john lewis", "zara"],
  "Transfers":     ["transfer", "faster payment", "standing order", "direct debit", "bacs"]
}
```

---

## Phase 2 — Windows PC: Core modules

Build these in order. Each is independently testable.

---

### Step 2.1 — Hasher (extraction/hasher.py)

The hasher is the foundation. The field extractor and category mapper both depend on `normalize_description`.

> **Rule:** `normalize_description` is for hashing only. The raw description is always stored in the database unchanged.

```python
# server/extraction/hasher.py
import re
import hashlib


def normalize_description(description: str) -> str:
    desc = description.lower()
    desc = re.sub(r'[^\w\s]', '', desc)      # strip punctuation
    desc = re.sub(r'\s+', ' ', desc).strip() # collapse whitespace
    return desc


def make_hash(date: str, amount_pence: int, description: str) -> str:
    normalized = normalize_description(description)
    fingerprint = f"{date}|{amount_pence}p|{normalized}"
    return hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
```

Test it:

```python
# In PowerShell with venv active
python -c "
from extraction.hasher import make_hash
h = make_hash('2025-04-14', 1299, 'TESCO METRO, London')
print(h)
# Same call always returns the same hash
print(make_hash('2025-04-14', 1299, 'TESCO METRO, London') == h)  # True
"
```

---

### Step 2.2 — Category Mapper (extraction/category_mapper.py)

Three-tier lookup on every call:

- **Tier 1 — Rules cache:** JSON file on disk, checked first. Microsecond lookup. Populated automatically.
- **Tier 2 — Keyword fallback:** `categories.json` substring match. Good from day one for common merchants.
- **Tier 3 — phi3:mini:** Called only when tiers 1 and 2 miss. Result written back to the rules cache — so each merchant is only ever LLM-categorized once.

```python
# server/extraction/category_mapper.py
import json
import os
import requests
from extraction.hasher import normalize_description
from config import CATEGORIES_PATH, RULES_CACHE_PATH, OLLAMA_HOST, OLLAMA_MODEL, OLLAMA_TIMEOUT


_kw_cache  = None
_kw_mtime  = 0.0
_rules     = None
CATEGORIES = [
    "Rent", "Groceries", "Eating out", "Transport", "Utilities",
    "Subscriptions", "Healthcare", "Shopping", "Savings", "Insurance",
    "Entertainment", "Transfers", "Salary", "Cash", "Other",
]


def _load_keywords() -> dict:
    global _kw_cache, _kw_mtime
    try:
        mtime = os.path.getmtime(CATEGORIES_PATH)
        if _kw_cache is None or mtime > _kw_mtime:
            with open(CATEGORIES_PATH) as f:
                _kw_cache = json.load(f)
            _kw_mtime = mtime
    except FileNotFoundError:
        _kw_cache = {}
    return _kw_cache


def _load_rules() -> dict:
    global _rules
    if _rules is None:
        try:
            with open(RULES_CACHE_PATH) as f:
                _rules = json.load(f)
        except FileNotFoundError:
            _rules = {}
    return _rules


def _save_rules(rules: dict):
    with open(RULES_CACHE_PATH, "w") as f:
        json.dump(rules, f, indent=2)


def _keyword_match(normalized: str) -> str | None:
    for category, kws in _load_keywords().items():
        if any(kw in normalized for kw in kws):
            return category
    return None


def _llm_categorize(description: str) -> str:
    category_list = ", ".join(CATEGORIES)
    prompt = (
        "You are a personal finance assistant. Categorize this bank transaction "
        "description into exactly one category from this list:\n"
        f"{category_list}\n\n"
        f"Transaction: {description}\n\n"
        "Reply with ONLY the category name. No explanation. No punctuation."
    )
    try:
        resp = requests.post(
            f"{OLLAMA_HOST}/api/generate",
            json={
                "model": OLLAMA_MODEL,
                "prompt": prompt,
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=OLLAMA_TIMEOUT,
        )
        resp.raise_for_status()
        result = resp.json().get("response", "").strip().strip(".")
        for category in CATEGORIES:
            if result.lower() == category.lower():
                return category
        print(f"[CategoryMapper] Unexpected LLM category: {result!r}")
        return "Other"
    except Exception as e:
        print(f"[CategoryMapper] LLM unavailable: {e}")
        return "Uncategorized"


def assign(description: str) -> str:
    """Three-tier lookup: rules cache → keywords → phi3:mini."""
    normalized = normalize_description(description)

    # Tier 1: rules cache (instant)
    rules = _load_rules()
    if normalized in rules:
        return rules[normalized]

    # Tier 2: keyword fallback
    kw = _keyword_match(normalized)
    if kw:
        rules[normalized] = kw
        _save_rules(rules)
        return kw

    # Tier 3: LLM (only for new merchants)
    category = _llm_categorize(description)
    rules[normalized] = category
    _save_rules(rules)
    return category
```

Test all three tiers:

```powershell
python -c "
from extraction.category_mapper import assign
print(assign('TESCO METRO London'))       # Tier 2 → Groceries
print(assign('NETFLIX.COM'))              # Tier 2 → Subscriptions
print(assign('AMZN MKTP UK*AB1CD2EF'))   # Tier 2 → Shopping
print(assign('LOCAL COFFEE ROASTERS'))    # Tier 3 → LLM decides, then caches
print(assign('AMZN MKTP UK*AB1CD2EF'))   # Tier 1 → Shopping (cache, instant)
"
```

If a merchant was cached incorrectly, edit or delete `rules_cache.json` and rerun the test.

---

### Step 2.3 — Field Extractor (extraction/field_extractor.py)

Parses raw text (from PDF/image) or CSV rows into canonical transaction dicts.

```python
# server/extraction/field_extractor.py
import re
import logging
from datetime import datetime, timezone

import dateparser

from extraction.hasher import make_hash
from extraction.category_mapper import assign

logger = logging.getLogger(__name__)

DATE_PATTERN = re.compile(
    r'(\d{1,2}[\/\-.]\d{1,2}[\/\-.]\d{2,4}'
    r'|\d{4}-\d{2}-\d{2}'
    r'|\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{2,4})',
    re.IGNORECASE,
)
AMOUNT_PATTERN = re.compile(r'£?([\d,]+\.\d{2})')
SUMMARY_LINE_RE = re.compile(
    r'\b(balance|money\s+in|money\s+out|total|statement|page\s+\d+)\b',
    re.IGNORECASE,
)
HEADER_NOISE_RE = re.compile(
    r'\b(description|date|type|money\s+in|money\s+out|balance)\b',
    re.IGNORECASE,
)

FUZZY_DATE_KWS   = ["date", "time", "posted", "transaction date", "value date"]
FUZZY_DESC_KWS   = ["description", "details", "narrative", "merchant", "payee", "memo"]
FUZZY_AMOUNT_KWS = ["amount", "debit", "credit", "value", "gbp", "sum"]
FUZZY_DEBIT_KWS  = ["debit", "money out", "paid out", "withdrawal"]
FUZZY_CREDIT_KWS = ["credit", "money in", "paid in", "deposit"]


def _pence(amount_str: str) -> int:
    return round(float(amount_str.replace(",", "").replace("£", "")) * 100)


def _parse_date(s: str) -> str | None:
    parsed = dateparser.parse(s, settings={"RETURN_AS_TIMEZONE_AWARE": False})
    return parsed.strftime("%Y-%m-%d") if parsed else None


def _clean_description(description: str) -> str:
    desc = re.sub(r'\s+', ' ', description).strip(" -|,")
    desc = re.sub(r'\b(type|money in|money out|balance)\b', '', desc, flags=re.IGNORECASE)
    return re.sub(r'\s+', ' ', desc).strip(" -|,")


def _looks_like_summary_or_header(line: str) -> bool:
    lower = line.lower()
    if "balance" in lower and re.search(r'\bmoney\s+(in|out)\b', lower):
        return True
    if "balance on" in lower:
        return True
    if SUMMARY_LINE_RE.search(lower) and not DATE_PATTERN.search(line):
        return True
    if HEADER_NOISE_RE.search(lower) and lower.count("description") + lower.count("balance") >= 2:
        return True
    return False


def _infer_direction_from_line(line: str) -> str:
    lower = line.lower()
    if re.search(r'\b(money\s+in|credit|paid\s+in|deposit)\b', lower):
        return "income"
    return "expense"


def _make_tx(date, amount_pence, description, source_type, direction="expense") -> dict:
    description = _clean_description(description)
    signed_for_hash = amount_pence if direction == "expense" else -amount_pence
    return {
        "date":         date,
        "description":  description,
        "amount_pence": amount_pence,
        "direction":    direction,
        "category":     assign(description),
        "hash":         make_hash(date, signed_for_hash, description),
        "is_duplicate": False,
        "imported_at":  datetime.now(timezone.utc).isoformat(),
        "source_type":  source_type,
    }


def _parse_text(raw: str, source_type: str) -> list:
    results = []
    for line in raw.splitlines():
        if "PAGE BREAK" in line:
            continue
        if _looks_like_summary_or_header(line):
            continue
        dm = DATE_PATTERN.search(line)
        am = AMOUNT_PATTERN.search(line)
        if not dm or not am:
            continue
        try:
            date = _parse_date(dm.group(1))
            if not date:
                continue
            amount_pence = _pence(am.group(1))
            start, end = dm.end(), am.start()
            desc = line[start:end].strip(" -|,") if start < end else line.strip()
            desc = _clean_description(desc or line.strip())
            if not desc or _looks_like_summary_or_header(desc):
                continue
            direction = _infer_direction_from_line(line)
            results.append(_make_tx(date, amount_pence, desc, source_type, direction))
        except Exception as e:
            logger.warning(f"Skipped line: {e} | {line!r}")
    return results


def _fuzzy_col(headers: list, keywords: list) -> str | None:
    for h in headers:
        if any(kw in h.lower() for kw in keywords):
            return h
    return None


def _parse_csv(rows: list, source_type: str) -> list:
    if not rows:
        return []
    headers    = list(rows[0].keys())
    date_col   = _fuzzy_col(headers, FUZZY_DATE_KWS)
    desc_col   = _fuzzy_col(headers, FUZZY_DESC_KWS)
    amount_col = _fuzzy_col(headers, FUZZY_AMOUNT_KWS)
    debit_col  = _fuzzy_col(headers, FUZZY_DEBIT_KWS)
    credit_col = _fuzzy_col(headers, FUZZY_CREDIT_KWS)
    results = []
    for row in rows:
        try:
            date_str   = (row.get(date_col)   or "").strip()
            desc_str   = (row.get(desc_col)   or "").strip()
            debit_str  = (row.get(debit_col)  or "").strip() if debit_col else ""
            credit_str = (row.get(credit_col) or "").strip() if credit_col else ""
            if debit_str:
                amount_str, direction = debit_str, "expense"
            elif credit_str:
                amount_str, direction = credit_str, "income"
            else:
                raw_amount = (row.get(amount_col) or "").strip()
                direction = "expense" if raw_amount.startswith("-") else "income"
                amount_str = raw_amount.lstrip("-")
            if not date_str or not amount_str:
                continue
            date = _parse_date(date_str)
            if not date:
                continue
            results.append(_make_tx(date, _pence(amount_str), desc_str, source_type, direction))
        except Exception as e:
            logger.warning(f"Skipped CSV row: {e} | {row}")
    return results


def extract_fields(raw, source_type: str) -> list:
    if source_type in ("pdf", "image"):
        return _parse_text(raw, source_type)
    if source_type == "csv":
        return _parse_csv(raw, source_type)
    return []
```

---

### Step 2.4 — Database Layer (db/database.py)

Owns all SQLite interaction. Nothing else touches the database directly.

```python
# server/db/database.py
import sqlite3
import threading
import logging
from dataclasses import dataclass, field as dc_field
from config import DB_PATH

logger = logging.getLogger(__name__)
_lock  = threading.Lock()
_conn: sqlite3.Connection | None = None


@dataclass
class InsertResult:
    inserted:   list = dc_field(default_factory=list)
    duplicates: list = dc_field(default_factory=list)
    errors:     list = dc_field(default_factory=list)


def _get_conn() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        _conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
    return _conn


def init_db() -> None:
    _get_conn().executescript("""
        CREATE TABLE IF NOT EXISTS transactions (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            date         TEXT    NOT NULL,
            description  TEXT    NOT NULL,
            amount_pence INTEGER NOT NULL,
            direction    TEXT    NOT NULL DEFAULT 'expense',
            category     TEXT    NOT NULL DEFAULT 'Uncategorized',
            hash         TEXT    NOT NULL UNIQUE,
            is_duplicate INTEGER NOT NULL DEFAULT 0,
            imported_at  TEXT    NOT NULL,
            source_type  TEXT    NOT NULL
        );
        CREATE INDEX IF NOT EXISTS idx_date     ON transactions(date);
        CREATE INDEX IF NOT EXISTS idx_category ON transactions(category);
        CREATE INDEX IF NOT EXISTS idx_direction ON transactions(direction);
        CREATE INDEX IF NOT EXISTS idx_hash     ON transactions(hash);
    """)
    try:
        _get_conn().execute("ALTER TABLE transactions ADD COLUMN direction TEXT NOT NULL DEFAULT 'expense'")
    except sqlite3.OperationalError:
        pass
    _get_conn().commit()


def insert_transactions(transactions: list) -> InsertResult:
    result = InsertResult()
    conn   = _get_conn()
    with _lock:
        try:
            conn.execute("BEGIN")
            for tx in transactions:
                exists = conn.execute(
                    "SELECT id FROM transactions WHERE hash = ?", (tx["hash"],)
                ).fetchone()
                if exists:
                    tx["is_duplicate"] = True
                    result.duplicates.append(tx)
                else:
                    try:
                        conn.execute(
                            """INSERT INTO transactions
                               (date,description,amount_pence,direction,category,hash,
                                is_duplicate,imported_at,source_type)
                               VALUES (?,?,?,?,?,?,?,?,?)""",
                            (tx["date"], tx["description"], tx["amount_pence"],
                             tx["direction"], tx["category"], tx["hash"], 0,
                             tx["imported_at"], tx["source_type"]),
                        )
                        result.inserted.append(tx)
                    except sqlite3.IntegrityError:
                        tx["is_duplicate"] = True
                        result.duplicates.append(tx)
            conn.execute("COMMIT")
        except Exception as e:
            conn.execute("ROLLBACK")
            result.errors.append(str(e))
    return result


def get_summary_by_category(start_date=None, end_date=None, direction="expense") -> list:
    q, p = "SELECT category, SUM(amount_pence) AS total_pence, COUNT(*) AS count FROM transactions WHERE is_duplicate=0 AND direction=?", [direction]
    if start_date: q += " AND date >= ?"; p.append(start_date)
    if end_date:   q += " AND date <= ?"; p.append(end_date)
    q += " GROUP BY category ORDER BY total_pence DESC"
    return [dict(r) for r in _get_conn().execute(q, p).fetchall()]


def get_summary_by_date(group_by="month", start_date=None, end_date=None) -> list:
    period = "substr(date,1,7)" if group_by == "month" else "date"
    q, p = f"""
        SELECT
            {period} AS period,
            SUM(CASE WHEN direction='expense' THEN amount_pence ELSE 0 END) AS expense_pence,
            SUM(CASE WHEN direction='income' THEN amount_pence ELSE 0 END) AS income_pence,
            SUM(CASE WHEN direction='income' THEN amount_pence ELSE -amount_pence END) AS net_pence,
            SUM(CASE WHEN direction='expense' THEN amount_pence ELSE 0 END) AS total_pence,
            COUNT(*) AS count
        FROM transactions
        WHERE is_duplicate=0
    """, []
    if start_date: q += " AND date >= ?"; p.append(start_date)
    if end_date:   q += " AND date <= ?"; p.append(end_date)
    q += " GROUP BY period ORDER BY period ASC"
    return [dict(r) for r in _get_conn().execute(q, p).fetchall()]


def get_duplicates() -> list:
    return [dict(r) for r in _get_conn().execute(
        "SELECT * FROM transactions WHERE is_duplicate=1 ORDER BY date DESC"
    ).fetchall()]


def dismiss_duplicate(tx_id: int) -> None:
    with _lock:
        _get_conn().execute("UPDATE transactions SET is_duplicate=0 WHERE id=?", (tx_id,))
        _get_conn().commit()


def delete_transaction(tx_id: int) -> None:
    with _lock:
        _get_conn().execute("DELETE FROM transactions WHERE id=?", (tx_id,))
        _get_conn().commit()
```

---

## Phase 3 — Windows PC: FastAPI server

---

### Step 3.1 — main.py (server entry point)

This is the HTTP boundary between the two machines. The Mac sends raw extracted text here; the server does all the processing and returns JSON.

```python
# server/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

from db.database import (
    init_db, insert_transactions, get_summary_by_category,
    get_summary_by_date, get_duplicates, dismiss_duplicate, delete_transaction,
)
from extraction.field_extractor import extract_fields
from config import SERVER_HOST, SERVER_PORT

app = FastAPI(title="Finance Server")


# ── Startup ──────────────────────────────────────────────────────────────────
@app.on_event("startup")
def startup():
    init_db()


# ── Request / response models ────────────────────────────────────────────────
class IngestRequest(BaseModel):
    raw: str | list      # str for pdf/image, list[dict] for csv
    source_type: str     # "pdf" | "image" | "csv"


class SummaryRequest(BaseModel):
    start_date: str | None = None
    end_date:   str | None = None
    group_by:   str        = "month"  # "month" | "day"


# ── Endpoints ────────────────────────────────────────────────────────────────
@app.post("/ingest")
def ingest(req: IngestRequest):
    """
    Receive raw extracted content from the Mac client.
    Run field extraction → hashing → categorization → DB insert.
    Return counts and any flagged duplicates.
    """
    transactions = extract_fields(req.raw, req.source_type)
    result = insert_transactions(transactions)
    return {
        "inserted":   len(result.inserted),
        "duplicates": len(result.duplicates),
        "errors":     result.errors,
    }


@app.get("/summary/category")
def summary_category(start_date: str = None, end_date: str = None, direction: str = "expense"):
    return get_summary_by_category(start_date, end_date, direction)


@app.get("/summary/date")
def summary_date(group_by: str = "month", start_date: str = None, end_date: str = None):
    return get_summary_by_date(group_by, start_date, end_date)


@app.get("/duplicates")
def duplicates():
    return get_duplicates()


@app.patch("/duplicates/{tx_id}/dismiss")
def dismiss(tx_id: int):
    dismiss_duplicate(tx_id)
    return {"ok": True}


@app.delete("/transactions/{tx_id}")
def delete(tx_id: int):
    delete_transaction(tx_id)
    return {"ok": True}


@app.get("/health")
def health():
    return {"status": "ok"}


# ── Run ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    uvicorn.run("main:app", host=SERVER_HOST, port=SERVER_PORT, reload=False)
```

Start the server:

```powershell
cd C:\financeserver
C:\financeserver-env\Scripts\activate
python main.py
# Server running on http://0.0.0.0:8000
```

Test it from the Windows PC itself:

```powershell
curl http://localhost:8000/health
# {"status":"ok"}
```

Test it from the Mac:

```bash
curl http://192.168.1.x:8000/health
# {"status":"ok"}
```

> **Windows Firewall:** If the Mac can't reach port 8000, add an inbound rule:
> Settings → Windows Security → Firewall → Advanced Settings → Inbound Rules → New Rule → Port 8000 TCP.

---

## Phase 4 — M1 Mac: Client scaffold

---

### Step 4.1 — Create the client project

```bash
mkdir -p ~/financeclient/{ingestion,api,visualization,ui}
touch ~/financeclient/{ingestion,api,visualization,ui}/__init__.py
touch ~/financeclient/ingestion/{router,pdf_extractor,image_extractor,csv_extractor}.py
touch ~/financeclient/api/client.py
touch ~/financeclient/visualization/charts.py
touch ~/financeclient/ui/main_window.py
touch ~/financeclient/{main,config}.py
```

---

### Step 4.2 — Client config.py

```python
# client/config.py

# Replace with your Windows PC's local IP
SERVER_URL = "http://192.168.1.x:8000"
```

---

## Phase 5 — M1 Mac: Ingestion modules

These are identical to the original ingestion layer — the Mac still does all file reading and OCR locally. It just sends the result to the server instead of processing it further.

---

### Step 5.1 — PDF Extractor (ingestion/pdf_extractor.py)

```python
# client/ingestion/pdf_extractor.py
import pdfplumber


def extract(file_path: str) -> str:
    pages = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            lines = []
            for table in (page.extract_tables() or []):
                for row in table:
                    joined = " | ".join(c or "" for c in row)
                    if joined.strip():
                        lines.append(joined)
            text = page.extract_text()
            if text:
                lines += [l.strip() for l in text.splitlines() if l.strip()]
            if lines:
                pages.append("\n".join(lines))
    output = "\n--- PAGE BREAK ---\n".join(pages)
    if not output.strip():
        raise ValueError("Empty PDF — no text extracted")
    return output
```

---

### Step 5.2 — Image Extractor (ingestion/image_extractor.py)

```python
# client/ingestion/image_extractor.py
import pytesseract
from PIL import Image, ImageOps, ImageFilter


def extract(file_path: str) -> str:
    img = Image.open(file_path).convert("L")
    if min(img.size) < 1000:
        img = img.resize([s * 2 for s in img.size], Image.LANCZOS)
    img = img.filter(ImageFilter.SHARPEN)
    img = ImageOps.autocontrast(img, cutoff=2)
    text = pytesseract.image_to_string(img, config="--oem 3 --psm 6", lang="eng")
    result = "\n".join(l.rstrip() for l in text.splitlines())
    if not result.strip():
        raise ValueError("OCR produced no text — image may be too low quality")
    return result
```

---

### Step 5.3 — CSV Extractor (ingestion/csv_extractor.py)

```python
# client/ingestion/csv_extractor.py
import csv


def extract(file_path: str) -> list:
    for enc in ("utf-8", "latin-1"):
        try:
            with open(file_path, encoding=enc, newline="") as f:
                sample = f.read(2048)
                f.seek(0)
                try:
                    dialect = csv.Sniffer().sniff(sample)
                except csv.Error:
                    dialect = csv.excel
                reader = csv.DictReader(f, dialect=dialect)
                rows = [
                    {k.strip(): v.strip() for k, v in r.items()}
                    for r in reader
                    if any(v.strip() for v in r.values())
                ]
            if len(rows) < 1:
                raise ValueError("CSV appears empty or has only a header row.")
            return rows
        except UnicodeDecodeError:
            continue
    raise ValueError("Could not decode CSV file.")
```

---

### Step 5.4 — Ingestion Router (ingestion/router.py)

```python
# client/ingestion/router.py
import os
from ingestion import pdf_extractor, image_extractor, csv_extractor

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif"}
CSV_EXTS   = {".csv", ".tsv"}
PDF_EXTS   = {".pdf"}


def route_file(file_path: str) -> dict:
    ext = os.path.splitext(file_path)[1].lower()
    try:
        if ext in PDF_EXTS:
            return {"source_type": "pdf",   "raw": pdf_extractor.extract(file_path),   "error": None}
        elif ext in IMAGE_EXTS:
            return {"source_type": "image", "raw": image_extractor.extract(file_path), "error": None}
        elif ext in CSV_EXTS:
            return {"source_type": "csv",   "raw": csv_extractor.extract(file_path),   "error": None}
        else:
            return {"source_type": None, "raw": None, "error": f"Unsupported file type: {ext}"}
    except Exception as e:
        return {"source_type": None, "raw": None, "error": str(e)}
```

---

## Phase 6 — M1 Mac: API client

This module is the only place on the Mac that knows the server URL. Everything else calls this.

---

### Step 6.1 — API client (api/client.py)

```python
# client/api/client.py
import requests
from config import SERVER_URL

TIMEOUT = 60  # seconds — allow time for LLM categorization on first import


def ingest(raw, source_type: str) -> dict:
    """Send raw extracted content to the server. Returns insert counts."""
    resp = requests.post(
        f"{SERVER_URL}/ingest",
        json={"raw": raw, "source_type": source_type},
        timeout=TIMEOUT,
    )
    resp.raise_for_status()
    return resp.json()


def get_category_summary(start_date=None, end_date=None) -> list:
    params = {}
    if start_date: params["start_date"] = start_date
    if end_date:   params["end_date"]   = end_date
    resp = requests.get(f"{SERVER_URL}/summary/category", params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def get_date_summary(group_by="month", start_date=None, end_date=None) -> list:
    params = {"group_by": group_by}
    if start_date: params["start_date"] = start_date
    if end_date:   params["end_date"]   = end_date
    resp = requests.get(f"{SERVER_URL}/summary/date", params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def get_duplicates() -> list:
    resp = requests.get(f"{SERVER_URL}/duplicates", timeout=10)
    resp.raise_for_status()
    return resp.json()


def dismiss_duplicate(tx_id: int) -> None:
    requests.patch(f"{SERVER_URL}/duplicates/{tx_id}/dismiss", timeout=10).raise_for_status()


def delete_transaction(tx_id: int) -> None:
    requests.delete(f"{SERVER_URL}/transactions/{tx_id}", timeout=10).raise_for_status()


def check_server() -> bool:
    """Returns True if the server is reachable."""
    try:
        requests.get(f"{SERVER_URL}/health", timeout=3).raise_for_status()
        return True
    except Exception:
        return False
```

---

## Phase 7 — M1 Mac: Visualization and UI

Charts are rendered locally on the Mac using matplotlib. The Mac fetches summary data from the server as JSON and renders it — no server-side chart generation.

---

### Step 7.1 — Charts (visualization/charts.py)

```python
# client/visualization/charts.py
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from api import client


def category_chart(start_date=None, end_date=None):
    data = client.get_category_summary(start_date, end_date)
    fig, ax = plt.subplots(figsize=(8, max(3, len(data) * 0.5)))
    if not data:
        ax.text(0.5, 0.5, "No transactions in this period",
                ha="center", va="center", transform=ax.transAxes)
        ax.axis("off")
        fig.tight_layout()
        return fig
    categories = [d["category"] for d in data]
    amounts    = [d["total_pence"] / 100 for d in data]
    colors = plt.cm.Set2.colors
    bars = ax.barh(categories, amounts,
                   color=[colors[i % len(colors)] for i in range(len(data))])
    for bar, amt in zip(bars, amounts):
        ax.text(bar.get_width() + max(amounts) * 0.01,
                bar.get_y() + bar.get_height() / 2,
                f"£{amt:.2f}", va="center", fontsize=9)
    ax.set_xlabel("Total spend (£)")
    ax.set_title("Spending by category")
    ax.invert_yaxis()
    fig.tight_layout()
    return fig


def timeline_chart(group_by="month", start_date=None, end_date=None):
    data = client.get_date_summary(group_by, start_date, end_date)
    fig, ax = plt.subplots(figsize=(9, 4))
    if not data:
        ax.text(0.5, 0.5, "No transactions in this period",
                ha="center", va="center", transform=ax.transAxes)
        ax.axis("off")
        fig.tight_layout()
        return fig
    periods = [d["period"] for d in data]
    amounts = [d["total_pence"] / 100 for d in data]
    ax.plot(periods, amounts, marker="o", linewidth=2, color="#185FA5")
    ax.fill_between(periods, amounts, alpha=0.15, color="#185FA5")
    ax.set_xticks(range(len(periods)))
    ax.set_xticklabels(periods, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("Total spend (£)")
    ax.set_title(f"Spending over time (by {group_by})")
    fig.tight_layout()
    return fig
```

---

### Step 7.2 — Main Window (ui/main_window.py)

```python
# client/ui/main_window.py
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QToolBar,
    QPushButton, QFileDialog, QProgressDialog, QTabWidget,
    QTableWidget, QTableWidgetItem, QStatusBar, QComboBox,
    QLabel, QMessageBox,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QDate
from PyQt6.QtWidgets import QDateEdit
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas

from ingestion.router import route_file
from api import client
from api.client import check_server
from visualization.charts import category_chart, timeline_chart


class ImportWorker(QThread):
    finished = pyqtSignal(object)
    error    = pyqtSignal(str)

    def __init__(self, file_path):
        super().__init__()
        self.file_path = file_path

    def run(self):
        try:
            routed = route_file(self.file_path)
            if routed["error"]:
                self.error.emit(routed["error"])
                return
            result = client.ingest(routed["raw"], routed["source_type"])
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Personal Finance")
        self.setMinimumSize(1100, 700)
        self._build_ui()
        self._check_server_status()
        self._refresh_charts()

    def _build_ui(self):
        toolbar = QToolBar()
        self.addToolBar(toolbar)

        upload_btn = QPushButton("Upload File")
        upload_btn.clicked.connect(self._upload)
        toolbar.addWidget(upload_btn)
        toolbar.addSeparator()

        toolbar.addWidget(QLabel("From:"))
        self.start_date = QDateEdit(QDate.currentDate().addMonths(-1))
        self.start_date.setCalendarPopup(True)
        toolbar.addWidget(self.start_date)

        toolbar.addWidget(QLabel("To:"))
        self.end_date = QDateEdit(QDate.currentDate())
        self.end_date.setCalendarPopup(True)
        toolbar.addWidget(self.end_date)

        self.group_combo = QComboBox()
        self.group_combo.addItems(["month", "day"])
        toolbar.addWidget(QLabel("Group by:"))
        toolbar.addWidget(self.group_combo)

        refresh_btn = QPushButton("Refresh Charts")
        refresh_btn.clicked.connect(self._refresh_charts)
        toolbar.addWidget(refresh_btn)

        self.tabs = QTabWidget()
        self.tab_cat      = QWidget()
        self.tab_timeline = QWidget()
        self.tab_dupes    = QWidget()
        self.tabs.addTab(self.tab_cat,      "Categories")
        self.tabs.addTab(self.tab_timeline, "Timeline")
        self.tabs.addTab(self.tab_dupes,    "Duplicates")
        for tab in (self.tab_cat, self.tab_timeline, self.tab_dupes):
            tab.setLayout(QVBoxLayout())

        self.setCentralWidget(self.tabs)
        self.setStatusBar(QStatusBar())

    def _check_server_status(self):
        if not check_server():
            self.statusBar().showMessage(
                "⚠ Windows PC server not reachable — check it is running on port 8000"
            )

    def _date_str(self, widget):
        return widget.date().toString("yyyy-MM-dd")

    def _refresh_charts(self):
        if not check_server():
            self.statusBar().showMessage("Server offline — charts cannot be refreshed")
            return
        start = self._date_str(self.start_date)
        end   = self._date_str(self.end_date)
        group = self.group_combo.currentText()
        for layout, fig in [
            (self.tab_cat.layout(),      category_chart(start, end)),
            (self.tab_timeline.layout(), timeline_chart(group, start, end)),
        ]:
            while layout.count():
                layout.takeAt(0).widget().deleteLater()
            layout.addWidget(FigureCanvas(fig))
        self._refresh_dupes()

    def _refresh_dupes(self):
        layout = self.tab_dupes.layout()
        while layout.count():
            layout.takeAt(0).widget().deleteLater()
        dupes = client.get_duplicates()
        self.tabs.setTabText(2, f"Duplicates ({len(dupes)})")
        table = QTableWidget(len(dupes), 7)
        table.setHorizontalHeaderLabels(
            ["ID", "Date", "Description", "Amount", "Category", "Source", "Action"]
        )
        for row, tx in enumerate(dupes):
            for col, val in enumerate([
                str(tx["id"]), tx["date"], tx["description"],
                f"£{tx['amount_pence'] / 100:.2f}", tx["category"], tx["source_type"],
            ]):
                table.setItem(row, col, QTableWidgetItem(val))
            action = QWidget()
            h = QHBoxLayout(action)
            h.setContentsMargins(2, 2, 2, 2)
            dismiss_btn = QPushButton("Dismiss")
            delete_btn  = QPushButton("Delete")
            tx_id = tx["id"]
            dismiss_btn.clicked.connect(lambda _, i=tx_id: self._dismiss(i))
            delete_btn.clicked.connect(lambda  _, i=tx_id: self._delete(i))
            h.addWidget(dismiss_btn)
            h.addWidget(delete_btn)
            table.setCellWidget(row, 6, action)
        table.resizeColumnsToContents()
        layout.addWidget(table)

    def _dismiss(self, tx_id):
        client.dismiss_duplicate(tx_id)
        self._refresh_dupes()

    def _delete(self, tx_id):
        client.delete_transaction(tx_id)
        self._refresh_dupes()

    def _upload(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Select File", "",
            "All supported (*.pdf *.jpg *.jpeg *.png *.webp *.csv *.tsv)"
            ";;PDF (*.pdf);;Images (*.jpg *.jpeg *.png *.webp);;CSV (*.csv *.tsv)"
        )
        if not path:
            return
        if not check_server():
            QMessageBox.critical(self, "Server offline",
                                 "Cannot import — Windows PC server is not reachable.")
            return
        self.progress = QProgressDialog(
            "Extracting locally, sending to server...", None, 0, 0, self
        )
        self.progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.progress.show()
        self.worker = ImportWorker(path)
        self.worker.finished.connect(self._on_import_done)
        self.worker.error.connect(self._on_import_error)
        self.worker.start()

    def _on_import_done(self, result):
        self.progress.close()
        n = result.get("inserted", 0)
        d = result.get("duplicates", 0)
        self.statusBar().showMessage(
            f"Imported {n} transactions. {d} duplicates flagged."
        )
        if result.get("errors"):
            QMessageBox.warning(self, "Import errors", "\n".join(result["errors"]))
        self._refresh_charts()

    def _on_import_error(self, msg):
        self.progress.close()
        QMessageBox.critical(self, "Import failed", msg)
```

---

### Step 7.3 — Entry point (main.py)

```python
# client/main.py
import sys
from PyQt6.QtWidgets import QApplication
from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Personal Finance")
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
```

---

## Phase 8 — Run and verify

---

### Step 8.1 — Start the Windows PC server

PowerShell window 1:

```powershell
ollama serve
```

PowerShell window 2:

```powershell
cd C:\financeserver
C:\financeserver-env\Scripts\activate
python ollama_proxy.py
```

PowerShell window 3:

```powershell
cd C:\financeserver
C:\financeserver-env\Scripts\activate
python main.py
```

Ollama, the proxy, and the FastAPI server must be running before the Mac app is launched.

---

### Step 8.2 — Launch the Mac client

```bash
cd ~/financeclient
source ~/.financeapp-env/bin/activate
python main.py
```

---

### Step 8.3 — End-to-end checklist

Work through these in order. Each one tests a specific path through the system.

1. Check the status bar on launch — it should not show a server warning
2. Upload a PDF bank statement → status bar shows imported transaction count
3. Upload the same PDF again → status bar shows duplicates flagged, 0 inserted
4. Upload a receipt image (JPG/PNG) → OCR extracts and inserts data
5. Upload a CSV export → rows are parsed and inserted
6. Categories tab → bar chart appears with spend by category
7. Timeline tab → line chart appears grouped by month
8. Duplicates tab → flagged transactions listed with Dismiss / Delete buttons
9. Dismiss a duplicate → it disappears and the tab count updates
10. Turn off the Windows PC → launch the Mac app → status bar warns server offline, upload is blocked gracefully
11. Restart the Windows PC server → refresh charts → data reappears unchanged
12. Edit `categories.json` on the Windows PC while the server is running → upload a file with that merchant → new category applied without restarting the server

---

## Phase 9 — Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| Status bar: "server not reachable" | FastAPI not running or wrong IP | Start `python main.py` on Windows PC. Check `SERVER_URL` in client `config.py` |
| Mac can reach proxy but not FastAPI | Windows Firewall blocking port 8000 | Add inbound rule for TCP port 8000 in Windows Security |
| Proxy works but all categories show Uncategorized | Ollama not running or proxy not running | Start Ollama, start `ollama_proxy.py`, then start FastAPI |
| Mac cannot reach `:9001/api/tags` | Proxy not running or Windows Firewall blocking port 9001 | Start `ollama_proxy.py` and add an inbound rule for TCP port 9001 |
| PDF import returns 0 transactions | Scanned PDF with no text layer | Convert to images, re-upload as image files |
| OCR output garbled | Low-res or skewed image | Scan at 300 DPI minimum. Straighten before uploading |
| CSV not parsed correctly | Unusual column headers | Edit `FUZZY_*_KWS` lists in `server/extraction/field_extractor.py` |
| Duplicate not detected | Description formatting differs between uploads | Run `normalize_description` manually on both descriptions and compare |
| Charts show blank / no data | Date range filter excludes all data | Widen the date range in the Mac toolbar and refresh |
| Server crashes on start | Port 8000 already in use | Change `SERVER_PORT` in `server/config.py` and `SERVER_URL` in `client/config.py` |

---

## Quick reference

### Start sequence (every session)

```
1. Windows PC: start Ollama       →  Ollama app or ollama serve
2. Windows PC: start proxy        →  python ollama_proxy.py  (in C:\financeserver)
3. Windows PC: start server       →  python main.py  (in C:\financeserver)
4. M1 Mac: start client           →  python main.py  (in ~/financeclient)
```

### Key files on Windows PC

| File | Purpose |
|---|---|
| `C:\financeserver\config.py` | All server paths and ports |
| `C:\financeserver\categories.json` | Keyword → category map. Edit anytime. |
| `C:\financeserver\rules_cache.json` | Auto-generated merchant cache. Delete to reset. |
| `C:\financeserver\finance.db` | SQLite database — all your transaction data |

### Key files on M1 Mac

| File | Purpose |
|---|---|
| `~/financeclient/config.py` | `SERVER_URL` — update if Windows PC IP changes |

### API endpoints (Windows PC :8000)

| Method | Endpoint | What it does |
|---|---|---|
| `POST` | `/ingest` | Receive raw text, extract, categorize, store |
| `GET` | `/summary/category` | Category totals for charts |
| `GET` | `/summary/date` | Time-series totals for charts |
| `GET` | `/duplicates` | List flagged duplicate transactions |
| `PATCH` | `/duplicates/{id}/dismiss` | Mark a duplicate as legitimate |
| `DELETE` | `/transactions/{id}` | Hard delete a transaction |
| `GET` | `/health` | Server liveness check |

### Dependencies

**Windows PC:**
```powershell
pip install fastapi uvicorn pydantic dateparser requests httpx
ollama pull phi3:mini
```

**M1 Mac:**
```bash
brew install tesseract
pip install pdfplumber pytesseract Pillow python-magic pyqt6 matplotlib requests
```
