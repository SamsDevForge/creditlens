# CreditLens 2.0 verification

Verified locally on 20 November 2026 using Python 3.12 and Node 24.

## Automated

41 tests cover typed/signed debit equivalence, decimal totals, a gross statement limit for cent-level output precision, split columns, explicit date order, malformed/invalid input, missing-month handling, short and one-sided evidence, duplicate rules, magnitude flags, recurring outflows, currency mismatch, duration-normalized comparisons and fixed-rate scenarios.

API checks cover import → review → export → delete, isolated workspace cookies, unknown identifiers, origin/header protection, upload limits, search/filter/pagination, spreadsheet-formula escaping, expiry, scenario validation and optional AI consent/configuration. Mocked-provider checks confirm aggregate-only sharing and sanitized failures.

JavaScript syntax and tracked-file credential/cache checks are part of the verification workflow. The tested dependency environment is recorded in requirements.lock.

## Browser

- Imported the original transactions.csv fixture: 61 transactions across 12 observed months; net cash flow −84,500 INR.
- Searched “Office Rent”: 12 matching records, with the original CSV record identifiers.
- Compared the imported fixture to the clearly labelled six-month sample using observed-month averages.
- Calculated a 500,000 INR, 10%, 36-month scenario: monthly payment displayed as 16,134 INR (rounded for display).
- Downloaded JSON through the UI; export contains normalized records and the report.
- Confirmed recurring sample payroll is listed separately; the generated sample has three review observations instead of flagging each payroll payment for size.
- Checked a 390-pixel mobile viewport: document content width 375 pixels, accounting for the scrollbar, with no horizontal page overflow.
- No browser warning/error entries were captured during these flows.

Screenshot: [sample overview](screenshots/overview.jpg). It shows generated demonstration records.

## Limits

Live Gemini was not called; it needs newly issued credentials. The UI keeps it disabled when unconfigured. Browser print output uses the print stylesheet; physical printing was not performed. No bank integration, production multi-user deployment, PDF extraction, validated credit-risk model or real lending decision is represented by these checks.
