# client/ingestion/pdf_extractor.py
import pdfplumber


def extract(file_path: str) -> str:
    pages = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            lines = []
            for table in page.extract_tables() or []:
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
