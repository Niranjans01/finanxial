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
    parsed = dateparser.parse(
        s,
        settings={
            "DATE_ORDER": "DMY",
            "PREFER_LOCALE_DATE_ORDER": False,
            "RETURN_AS_TIMEZONE_AWARE": False,
        },
    )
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


