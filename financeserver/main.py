from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import uvicorn

from db.database import (
    init_db, insert_transactions, get_summary_by_category,
    get_summary_by_date, get_duplicates, dismiss_duplicate, delete_transaction,
)
from extraction.field_extractor import extract_fields
from config import SERVER_HOST, SERVER_PORT


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Finance Server", lifespan=lifespan)


# ── Startup ──────────────────────────────────────────────────────────────────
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
    if direction not in {"expense", "income"}:
        raise HTTPException(status_code=400, detail="direction must be 'expense' or 'income'")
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
