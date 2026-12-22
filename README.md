# CreditLens

A local-first workspace for reviewing business transaction statements. Import one CSV, explore cash flow, trace unusual entries, compare statements and export the evidence behind the review.

[Try the public demo](https://creditlens-india.vercel.app/) with **Try sample**. Use synthetic data only. Demo storage is temporary and uploads are limited to 4 MB.

![CreditLens sample workspace](docs/screenshots/overview.jpg)

[Run locally](#run-locally) · [CSV format and example](#import-format) · [Analysis methodology](#methodology) · [Verification report](docs/VERIFICATION.md)

## Explore the workspace

- **One statement, consistent calculations:** signed amounts, typed credit/debit amounts, or separate debit/credit columns; decimal totals and explicit date order.
- **Cash-flow overview:** inflow, outflow, net movement, monthly table/chart, supplied categories and recurring outflows.
- **Explainable review:** component-level cash-flow indicator, missing-data limits, duplicate candidates and robust magnitude flags linked to source CSV records.
- **Transaction explorer:** text search, flow and flagged filters, pagination and safe CSV export.
- **Statement library:** workspace isolation, 24-hour expiry, individual deletion and reopening.
- **Comparison:** monthly averages across two imported statements, with currency and overlap checks.
- **Repayment illustration:** fixed-rate monthly payments, total interest and comparison with observed monthly net cash flow.
- **Reports:** full JSON download and browser print output.
- **Optional AI commentary:** explicit consent; only aggregate statistics are sent to Gemini. Core features need no API key.

## Run locally

Python 3.12 or newer is required. No Node installation or frontend build is needed to run the app.

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn creditlens.backend.main:app --host 127.0.0.1 --port 8000
```

**macOS and Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn creditlens.backend.main:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. Keep this terminal running. Use **Try sample** for clearly labelled generated demonstration data, or import a CSV. A root `start.bat` is included for Windows after environment setup.

For the exact dependency versions used during verification, install `requirements.lock` instead. It includes test dependencies.

## Import format

UTF-8 CSV, up to 5 MB and 20,000 data records, with total absolute movement at most 1 trillion currency units for cent-level output precision. Choose the statement currency and date order before import. ISO dates are unambiguous.

```csv
date,description,amount,type,category
2026-01-05,Customer receipt,50000,credit,Sales
2026-01-12,Office rent,12000,debit,Operations
```

Supported forms:

1. `date,amount`: positive inflow, negative outflow.
2. `date,amount,type`: credit/debit (also CR/DR and documented synonyms) determines direction. Negative debit amounts are handled consistently; normalizations are reported.
3. `date,debit,credit`: nonnegative amounts, with one nonzero direction per row.

Aliases include transaction_date/value_date, narration/particulars, deposit/withdrawal, and transaction_amount. Comma, tab and semicolon delimiters are recognized. Description/category are optional. A currency column, if present, must match your selection. Currency conversion is not performed.

Invalid dates, unknown directions, nonfinite values, inconsistent columns and ambiguous number formats produce row-level errors; they are never silently replaced with zero or dropped. Source row numbers refer to CSV record order including the header, rather than spreadsheet row numbers after sorting.

PDF imports are explicitly unsupported in this version. The prototype's keyword-count PDF score could not establish financial health; export a transaction CSV from the source system instead.

## Methodology

The review indicator is an **exploratory cash-flow heuristic**, not a validated credit score or lending decision:

| Component | Weight | Formula |
|---|---:|---|
| Cash-flow coverage | 40% | min(100, total inflow / total outflow × 60) |
| Positive-month share | 35% | nonnegative observed months / observed months × 100 |
| Inflow consistency | 25% | max(0, 100 × (1 − population standard deviation / mean monthly inflow)) |

It is unavailable with fewer than three observed months, missing intervening months, or a missing cash-flow direction. Missing evidence is not a zero score. Data-quality notes are independent of the indicator. Boundary months may be partial.

Potential duplicates share date, signed amount and normalized description. Magnitude flags require at least eight same-direction transactions and exceed Q3 + 3 × IQR (inclusive quartiles); a zero IQR does not produce a magnitude flag. Similar same-description monthly outflow totals over at least three months, with variation at most 15%, are shown as potential recurring commitments and are excluded from magnitude-only flags. Duplicate checks still apply. These rules do not prove fraud or validate a transaction.

Recorded cash inflows/outflows are not accounting revenue/expenses or profit. The app does not infer balance-sheet ratios, company age, verified business facts, industry percentiles or approval decisions from a ledger.

## Storage and optional AI

- Normalized records and reports live in local SQLite under ignored `.data/`; the application does not retain the raw CSV. Framework upload spooling may temporarily use the OS temp directory during the request.
- Random HttpOnly, same-site workspace cookies isolate records. This is a local workspace boundary, not a user-account system.
- Records expire after 24 hours and are purged on subsequent access. Delete them earlier in the library. Clearing the workspace cookie loses access to those records until expiry; it does not immediately erase them.
- Host validation, same-origin mutation checks, bounded uploads and a restrictive content-security policy are included.
- Keep the default loopback binding for local use. Public multi-user hosting requires authenticated access and an appropriate data policy; that is outside this local application's scope.

Optional Gemini setup:

1. Copy `.env.example` to a local `.env`, add a newly issued `GEMINI_API_KEY`, and choose a model available in your provider account.
2. Start with `python -m uvicorn creditlens.backend.main:app --env-file .env --host 127.0.0.1 --port 8000` using the virtual-environment Python.
3. In the overview, confirm sharing aggregate statistics and click **Generate commentary**.

No company name, transaction descriptions, raw records or files are sent. Provider errors leave the deterministic report intact. Live provider behavior requires your own credentials; automated tests use a mocked provider.

The predecessor repositories contained exposed credentials, including in deleted-file history. Revoke those credentials at their providers. Do not reuse them or publish private backups.

## Verify

```sh
python -m pip install -r requirements-dev.txt
python -m pytest -q
node --check creditlens/frontend/app.js
python scripts/check_secrets.py
```

Use virtual-environment Python for each Python command. Node is needed only for the JavaScript syntax check. GitHub Actions runs these checks on pushes and PRs. See [verification evidence](docs/VERIFICATION.md).

## Structure

```text
creditlens/backend/engine.py  CSV normalization, cash flow, review rules, comparison and scenarios
creditlens/backend/store.py   Expiring, workspace-scoped SQLite records
creditlens/backend/main.py    API, optional AI boundary and static frontend
creditlens/frontend/         Buildless responsive interface
creditlens/sample_data/      Import template, labelled demo and original fixtures
tests/                       Arithmetic, import, isolation and API regressions
```

The 2.0 API uses `/api/statements`, `/api/upload`, `/api/compare` and statement-specific scenario/export/narrative routes. The older analyzer/benchmark APIs were replaced with this shared statement model; the OpenAPI schema is available at `/docs`.

The original repository did not specify a source license. No new source license has been selected in this update.
