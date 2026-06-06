import json
import os
import requests
from extraction.hasher import normalize_description
from config import CATEGORIES_PATH, RULES_CACHE_PATH, OLLAMA_HOST, OLLAMA_MODEL, OLLAMA_TIMEOUT


_kw_cache  = None
_kw_mtime  = 0.0
_rules     = None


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
    prompt = (
        "You are a personal finance assistant. Categorize this bank transaction "
        "description into exactly one category from this list:\n"
        "Rent, Groceries, Eating out, Transport, Utilities, Subscriptions, "
        "Healthcare, Shopping, Savings, Insurance, Entertainment, Transfers, "
        "Salary, Cash, Other\n\n"
        f"Transaction: {description}\n\n"
        "Reply with ONLY the category name. No explanation. No punctuation."
    )
    try:
        resp = requests.post(
            f"{OLLAMA_HOST}/api/generate",
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
            timeout=OLLAMA_TIMEOUT,
        )
        resp.raise_for_status()
        result = resp.json().get("response", "").strip()
        return result if result else "Other"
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