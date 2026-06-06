# client/ingestion/router.py
import os

from ingestion import csv_extractor, image_extractor, pdf_extractor

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".tiff", ".tif"}
CSV_EXTS = {".csv", ".tsv"}
PDF_EXTS = {".pdf"}


def route_file(file_path: str) -> dict:
    ext = os.path.splitext(file_path)[1].lower()
    try:
        if ext in PDF_EXTS:
            return {
                "source_type": "pdf",
                "raw": pdf_extractor.extract(file_path),
                "error": None,
            }
        elif ext in IMAGE_EXTS:
            return {
                "source_type": "image",
                "raw": image_extractor.extract(file_path),
                "error": None,
            }
        elif ext in CSV_EXTS:
            return {
                "source_type": "csv",
                "raw": csv_extractor.extract(file_path),
                "error": None,
            }
        else:
            return {
                "source_type": None,
                "raw": None,
                "error": f"Unsupported file type: {ext}",
            }
    except Exception as e:
        return {"source_type": None, "raw": None, "error": str(e)}
