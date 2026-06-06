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
