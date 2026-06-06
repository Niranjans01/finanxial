# Agent Guide

## What We Are Building

This repository is a local, offline personal finance categorizer. It helps a user import bank statement files, extract transactions, categorize them, store them locally, and view summaries without sending financial data to cloud services.

The project is split into two Python applications:

- `financeclient/`: desktop client that runs on the M1 Mac for file selection, local extraction, server calls, and chart/table display.
- `financeserver/`: FastAPI server that runs on the Windows PC for transaction parsing, categorization, duplicate detection, SQLite persistence, and summary APIs.

The intended deployment is explicit: the Mac runs the client UI and local file extraction; the Windows PC runs the server, SQLite database, Ollama, and local model categorization. Data should stay on the local network.

## Current Goal

The goal is to build a reliable local personal finance workflow:

1. The user uploads a PDF, image, CSV, or TSV bank statement in the desktop client.
2. The Mac client extracts raw transaction text or rows locally.
3. The Mac client sends only extracted raw content over the local network to the Windows FastAPI server.
4. The server converts raw content into normalized transactions.
5. The Windows server assigns categories using cached rules, keyword matches, and optionally Ollama running locally on the Windows PC.
6. The Windows server stores new transactions in SQLite and flags duplicates.
7. The Mac client displays category summaries, timeline summaries, and duplicate-management tools.

## Repository Map

- `Tutorial.md`: broader build tutorial and intended architecture.
- `financeclient/main.py`: PyQt6 client entry point.
- `financeclient/config.py`: client server URL configuration.
- `financeclient/ingestion/`: PDF, image, CSV/TSV extraction and routing.
- `financeclient/api/client.py`: HTTP client for server API calls.
- `financeclient/ui/main_window.py`: main desktop UI.
- `financeclient/visualization/charts.py`: matplotlib charts.
- `financeserver/main.py`: FastAPI app and API endpoints.
- `financeserver/config.py`: server paths, host/port, Ollama settings.
- `financeserver/db/database.py`: SQLite schema, inserts, summaries, duplicate actions.
- `financeserver/extraction/field_extractor.py`: transaction parsing from text or CSV rows.
- `financeserver/extraction/category_mapper.py`: category assignment.
- `financeserver/extraction/hasher.py`: transaction normalization and duplicate hash generation.
- `financeserver/categories.json`: editable keyword-to-category source data.
- `financeserver/tests/`: pytest coverage for server behavior.

## Design Principles

- Keep the system local-first and offline-friendly.
- Do not introduce cloud APIs for finance data unless the user explicitly changes the goal.
- Prefer deterministic parsing, caching, and keyword rules before local LLM categorization.
- Treat financial data as sensitive. Avoid unnecessary logging of raw statements or full transaction payloads.
- Keep server behavior testable with focused pytest coverage.
- Preserve the client/server separation: extraction and UI stay in `financeclient`; parsing, categorization, storage, and summaries stay in `financeserver`.

## Development Notes

- Server dependencies are listed in `financeserver/requirements.txt`.
- Run server tests from `financeserver/` with `pytest`.
- The server can be started with `python main.py` or `uvicorn main:app --host 0.0.0.0 --port 8000`.
- Runtime files such as `finance.db`, `rules_cache.json`, `.env`, `.venv/`, `.pytest_cache/`, and `__pycache__/` should not be treated as source changes.
- `categories.json` is source data and may be edited when improving deterministic categorization.

## API Surface

Current server endpoints:

- `POST /ingest`: accepts extracted raw content and a source type.
- `GET /summary/category`: returns category totals for `expense` or `income`.
- `GET /summary/date`: returns timeline summaries by day or month.
- `GET /duplicates`: returns transactions marked as duplicates.
- `PATCH /duplicates/{tx_id}/dismiss`: marks a duplicate as accepted.
- `DELETE /transactions/{tx_id}`: deletes a transaction.
- `GET /health`: health check.

## Ask Before Guessing

Ask the user when any of these are unclear:

- Which banks or statement formats need first-class support.
- Whether the app should support multi-user, multi-account, or household-level separation.
- Whether categories are fixed or should be user-editable through the UI.
- Whether duplicate handling should store rejected duplicates, merge them, or simply skip them.
- Whether income, expenses, transfers, and savings should be modeled as separate transaction types.
- Whether the target client remains macOS PyQt6 or should also support Windows/Linux.
- Whether Ollama is required, optional, or should be replaced by deterministic rules only.

## Known Direction

The current implementation already supports expense and income summaries, duplicate detection, local SQLite persistence, and optional Ollama categorization. Future work should improve import accuracy, UI ergonomics, category management, and resilience around local-network server availability.
