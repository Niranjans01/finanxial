# client/ingestion/image_extractor.py
import pytesseract
from PIL import Image, ImageFilter, ImageOps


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
