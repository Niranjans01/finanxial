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