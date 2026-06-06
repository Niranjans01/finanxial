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


def get_category_summary(start_date=None, end_date=None, direction="expense") -> list:
    params = {}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    if direction:
        params["direction"] = direction
    resp = requests.get(f"{SERVER_URL}/summary/category", params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def get_date_summary(group_by="month", start_date=None, end_date=None) -> list:
    params = {"group_by": group_by}
    if start_date:
        params["start_date"] = start_date
    if end_date:
        params["end_date"] = end_date
    resp = requests.get(f"{SERVER_URL}/summary/date", params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def get_duplicates() -> list:
    resp = requests.get(f"{SERVER_URL}/duplicates", timeout=10)
    resp.raise_for_status()
    return resp.json()


def dismiss_duplicate(tx_id: int) -> None:
    requests.patch(
        f"{SERVER_URL}/duplicates/{tx_id}/dismiss", timeout=10
    ).raise_for_status()


def delete_transaction(tx_id: int) -> None:
    requests.delete(f"{SERVER_URL}/transactions/{tx_id}", timeout=10).raise_for_status()


def check_server() -> bool:
    """Returns True if the server is reachable."""
    try:
        requests.get(f"{SERVER_URL}/health", timeout=3).raise_for_status()
        return True
    except Exception:
        return False
