# CreditLens

CreditLens helps small businesses and bookkeepers review cash flow from a transaction CSV. See where money went, check unusual entries against the original rows, and compare monthly results across statements.

**[Open the live demo](https://creditlens-india.vercel.app/)** and select **Try sample**. Start in **Cash flow** to find a month with higher spending, then open **Transactions** to inspect individual payments.

Use synthetic data only on the public demo. Its storage is temporary. [Run CreditLens locally](#run-locally) to review your own statements.

![CreditLens sample workspace](docs/screenshots/overview.jpg)

## What you can do

| Your question | Where to look | What to check |
| --- | --- | --- |
| Why did the cash balance change? | Overview and Cash flow | Compare monthly inflows, outflows and net movement. Look for recurring costs such as rent. |
| Did we pay a supplier twice? | Review queue | Trace possible duplicates and unusually large payments to their CSV rows. Verify each flag against an invoice or receipt. |
| Which payments went to one vendor? | Transactions | Search descriptions, filter by direction or review status, and export matching rows as CSV. |
| Did cash flow improve this quarter? | Compare statements | Import two periods in the same currency. Compare averages per observed month and check for overlapping dates or partial months. |
| How would a loan payment affect cash flow? | Repayment scenario | Enter the principal, annual rate and term. Compare the estimated fixed monthly payment and total interest with past cash flow. |
| How can I share the review? | Statement library and reports | Reopen a statement, print the report or download the full analysis as JSON. Delete the statement when finished. |

## Key details

- **Input** — UTF-8 CSV with up to 20,000 rows. The public demo allows 4 MB and the local app allows 5 MB. [See CSV examples](#import-format).
- **Currencies** — INR, USD, EUR and GBP. Each statement uses one currency. CreditLens does no currency conversion.
- **Storage** — Each local workspace holds up to 20 statements for 24 hours. Demo records can disappear sooner.
- **Analysis** — The [cash-flow indicator](#methodology) combines coverage, positive months and inflow consistency. It cannot determine creditworthiness or confirm fraud.
- **API keys** — Core features work without a key. [Optional Gemini commentary](#storage-and-optional-ai) requires a key and your consent to share aggregate statistics.

### Does CreditLens analyze stocks?

Open the [Stock analyzer](https://creditlens-india.vercel.app/#stocks), enter a ticker such as AAPL and select **Analyze stock**. The analyzer requests the latest 60 one-minute bars from Twelve Data. Check the UTC timestamps, price range and percentage change across the displayed window. Results are cached for up to one minute per server instance. Market hours and plan coverage affect availability.

For local use set `TWELVE_DATA_API_KEY` on the server. Set `GEMINI_API_KEY` for automatic stock commentary. Gemini receives the ticker, exchange, currency and summary statistics from the displayed price window. Statement commentary still requires consent. Each server instance allows five Gemini requests per minute and reuses recent stock summaries for identical snapshots. Stock lookups are public and limited to eight upstream calls per minute per instance. Confirm public display rights before hosting. Keep credentials out of source control.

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

UTF-8 CSV, up to 5 MB locally or 4 MB on the public demo, with up to 20,000 data records, with total absolute movement at most 1 trillion currency units for cent-level output precision. Choose the statement currency and date order before import. ISO dates are unambiguous.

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
