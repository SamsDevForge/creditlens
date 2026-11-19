"""Deterministic statement parsing and review; no external calls or lending decisions."""
from __future__ import annotations

import csv
import hashlib
import io
import re
import statistics
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MAX_ROWS = 20_000
MAX_MONTHS = 240
MAX_AMOUNT = Decimal("1000000000000")
ALIASES = {
    "date": ("date", "transaction_date", "value_date", "txn_date", "posting_date"),
    "amount": ("amount", "net_amount", "transaction_amount", "value"),
    "type": ("type", "transaction_type", "txn_type", "direction", "dr_cr"),
    "credit": ("credit", "credits", "credit_amount", "deposit", "deposits", "inflow"),
    "debit": ("debit", "debits", "debit_amount", "withdrawal", "withdrawals", "outflow"),
    "description": ("description", "narration", "particulars", "details", "memo"),
    "category": ("category", "transaction_category"),
    "currency": ("currency", "currency_code"),
}
CREDIT = {"credit", "cr", "c", "inflow", "income", "revenue", "deposit"}
DEBIT = {"debit", "dr", "d", "outflow", "expense", "payment", "withdrawal"}


class StatementError(ValueError):
    def __init__(self, message: str, issues: list | None = None):
        super().__init__(message)
        self.issues = issues or []


def money(value) -> float:
    return float(Decimal(str(value)).quantize(Decimal(".01"), rounding=ROUND_HALF_UP))


def number(value: str) -> Decimal:
    value = value.strip().replace("₹", "").replace("$", "").replace("€", "").replace("£", "").strip()
    grouping = value.strip("()-+").split(".")[0]
    if "," in grouping and not re.fullmatch(r"(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3})", grouping):
        raise ValueError("Use a decimal point for cents and valid thousands grouping.")
    value = value.replace(",", "")
    if value.startswith("(") and value.endswith(")"):
        value = "-" + value[1:-1]
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d{0,2})?|\.\d{1,2})", value):
        raise ValueError("Amount must use ordinary decimal notation with at most two decimal places.")
    try:
        result = Decimal(value)
    except InvalidOperation:
        raise ValueError("Amount must be a number.") from None
    if not result.is_finite() or abs(result) > MAX_AMOUNT:
        raise ValueError("Amount must be finite and no larger than 1 trillion.")
    if result != result.quantize(Decimal(".01")):
        raise ValueError("Amount must have at most two decimal places.")
    return result


def parse_date(value: str, date_order: str) -> date:
    value = value.strip()
    formats = ["%Y-%m-%d", "%Y/%m/%d", "%d-%b-%Y", "%d %b %Y"]
    formats += ["%d/%m/%Y", "%d-%m-%Y"] if date_order == "DMY" else ["%m/%d/%Y", "%m-%d-%Y"]
    for fmt in formats:
        try:
            parsed = datetime.strptime(value, fmt).date()
            if parsed.year < 1900 or parsed.year > 2100:
                raise ValueError
            return parsed
        except ValueError:
            pass
    raise ValueError("Date must be ISO YYYY-MM-DD or match the selected date order (1900–2100).")


def parse_statement(content: bytes, date_order: str = "DMY", currency: str = "INR") -> dict:
    if date_order not in {"DMY", "MDY"}:
        raise StatementError("Choose DMY or MDY date order.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise StatementError("Save the file as UTF-8 CSV and try again.") from None
    if "\x00" in text or not text.strip():
        raise StatementError("Upload a nonempty UTF-8 CSV.")
    try:
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect, strict=True)
    try:
        raw_headers = reader.fieldnames or []
        headers = [re.sub(r"[\s/-]+", "_", (h or "").strip().lower()) for h in raw_headers]
        if len(headers) != len(set(headers)) or len(headers) > 30:
            raise StatementError("Column names must be unique; use at most 30 columns.")
        mapping = {key: next((raw_headers[headers.index(alias)] for alias in aliases if alias in headers), None)
                   for key, aliases in ALIASES.items()}
        split = bool(mapping["credit"] and mapping["debit"])
        if not mapping["date"] or (not mapping["amount"] and not split):
            raise StatementError("CSV needs a date column and either amount or separate debit and credit columns.")
        transactions, issues, sign_overrides = [], [], 0
        for row_number, row in enumerate(reader, start=2):
            if row_number > MAX_ROWS + 1:
                raise StatementError(f"Use at most {MAX_ROWS:,} transaction rows.")
            if not any(str(v or "").strip() for v in row.values()):
                continue
            try:
                if None in row or any(v is None for v in row.values()):
                    raise ValueError("Column count differs from the header.")
                when = parse_date(row[mapping["date"]], date_order)
                if mapping["currency"] and row[mapping["currency"]].strip().upper() != currency:
                    raise ValueError("Row currency must match the declared statement currency.")
                amount_fields = [mapping["credit"], mapping["debit"]] if split else [mapping["amount"]]
                for field in amount_fields:
                    for symbol, symbol_currency in {"₹": "INR", "$": "USD", "€": "EUR", "£": "GBP"}.items():
                        if symbol in row[field] and symbol_currency != currency:
                            raise ValueError("Amount symbol does not match the declared currency.")
                if split:
                    credit = number(row[mapping["credit"]]) if row[mapping["credit"]].strip() else Decimal(0)
                    debit = number(row[mapping["debit"]]) if row[mapping["debit"]].strip() else Decimal(0)
                    if credit < 0 or debit < 0 or (credit and debit):
                        raise ValueError("Separate debit/credit columns require nonnegative values and only one nonzero amount per row.")
                    amount = credit - debit
                else:
                    amount = number(row[mapping["amount"]])
                    direction = row.get(mapping["type"], "").strip().lower()
                    if direction:
                        if direction not in CREDIT | DEBIT:
                            raise ValueError("Transaction type must be credit/CR/inflow or debit/DR/outflow.")
                        signed = abs(amount) if direction in CREDIT else -abs(amount)
                        sign_overrides += int(signed != amount)
                        amount = signed
                if not amount:
                    raise ValueError("Zero-amount transactions cannot be reviewed.")
                description = row.get(mapping["description"], "").strip()
                category = row.get(mapping["category"], "").strip()
                if len(description) > 500 or len(category) > 80:
                    raise ValueError("Description exceeds 500 characters or category exceeds 80.")
                transactions.append({"row": row_number, "date": when.isoformat(), "amount": money(amount),
                                     "description": description or "Unspecified transaction", "category": category or "Uncategorized"})
            except (ValueError, InvalidOperation) as exc:
                if len(issues) < 30:
                    issues.append({"row": row_number, "message": str(exc)})
        if issues:
            raise StatementError("Fix the indicated rows and upload again. No rows were silently dropped.", issues)
    except csv.Error:
        raise StatementError("CSV is malformed. Check quoted fields and column counts.") from None
    if not transactions:
        raise StatementError("The CSV has no transaction rows.")
    gross = sum((abs(Decimal(str(t["amount"]))) for t in transactions), Decimal(0))
    if gross > MAX_AMOUNT:
        raise StatementError("Total absolute statement movement must not exceed 1 trillion; split larger statements to preserve cent-level output precision.")
    transactions.sort(key=lambda t: (t["date"], t["row"]))
    first, last = transactions[0]["date"][:7], transactions[-1]["date"][:7]
    span = (int(last[:4]) - int(first[:4])) * 12 + int(last[5:]) - int(first[5:]) + 1
    if span > MAX_MONTHS:
        raise StatementError("Limit each statement to a 20-year period.")
    return {"transactions": transactions, "date_order": date_order, "sign_overrides": sign_overrides,
            "sha256": hashlib.sha256(content).hexdigest()}


def analyze(parsed: dict, company: str, currency: str, filename: str) -> dict:
    tx = parsed["transactions"]
    by_month, categories = defaultdict(list), defaultdict(lambda: Decimal(0))
    for t in tx:
        by_month[t["date"][:7]].append(t)
        if t["amount"] < 0:
            categories[t["category"]] += abs(Decimal(str(t["amount"])))
    monthly = []
    for month, rows in sorted(by_month.items()):
        inflow = sum((Decimal(str(t["amount"])) for t in rows if t["amount"] > 0), Decimal(0))
        outflow = sum((-Decimal(str(t["amount"])) for t in rows if t["amount"] < 0), Decimal(0))
        monthly.append({"month": month, "inflow": money(inflow), "outflow": money(outflow),
                        "net": money(inflow - outflow), "transactions": len(rows)})
    first, last = monthly[0]["month"], monthly[-1]["month"]
    start_index, end_index = int(first[:4]) * 12 + int(first[5:]) - 1, int(last[:4]) * 12 + int(last[5:]) - 1
    missing = [f"{i // 12:04d}-{i % 12 + 1:02d}" for i in range(start_index, end_index + 1)
               if f"{i // 12:04d}-{i % 12 + 1:02d}" not in by_month]
    inflow = money(sum((Decimal(str(m["inflow"])) for m in monthly), Decimal(0)))
    outflow = money(sum((Decimal(str(m["outflow"])) for m in monthly), Decimal(0)))
    net = money(Decimal(str(inflow)) - Decimal(str(outflow)))
    nets, inflows = [m["net"] for m in monthly], [m["inflow"] for m in monthly]
    n = len(monthly)
    cv = statistics.pstdev(inflows) / statistics.mean(inflows) if n >= 3 and inflow > 0 else None
    negative = sum(value < 0 for value in nets)
    margin = round(net / inflow * 100, 2) if inflow else None
    flags, tx_flags = [], defaultdict(list)
    recurring_groups = defaultdict(list)
    for t in tx:
        if t["amount"] < 0 and t["description"] != "Unspecified transaction":
            recurring_groups[t["description"].strip().casefold()].append(t)
    recurring, recurring_rows = [], set()
    for rows in recurring_groups.values():
        totals = defaultdict(float)
        for row in rows:
            totals[row["date"][:7]] += abs(row["amount"])
        values = list(totals.values())
        if len(values) >= 3 and statistics.pstdev(values) / statistics.mean(values) <= .15:
            recurring_rows.update(r["row"] for r in rows)
            recurring.append({"description": rows[0]["description"], "observed_months": len(values),
                              "monthly_average": money(statistics.mean(values)),
                              "note": "Similar outflow totals across at least three observed months; verify that this is an ongoing commitment."})
    duplicate_groups = defaultdict(list)
    for t in tx:
        duplicate_groups[(t["date"], t["amount"], t["description"].strip().casefold())].append(t["row"])
    for rows in duplicate_groups.values():
        if len(rows) > 1:
            flags.append({"kind": "duplicate", "severity": "review", "title": "Potential repeated entry",
                          "detail": "Date, signed amount and description match. This may be legitimate; verify the source.",
                          "rows": rows})
            for row in rows:
                tx_flags[row].append("Possible duplicate")
    for direction in (1, -1):
        group = [t for t in tx if t["amount"] * direction > 0]
        if len(group) < 8:
            continue
        amounts = sorted(abs(t["amount"]) for t in group)
        quartiles = statistics.quantiles(amounts, n=4, method="inclusive")
        iqr = quartiles[2] - quartiles[0]
        # Equal-valued populations have no useful IQR-based magnitude threshold.
        if iqr <= 0:
            continue
        threshold = quartiles[2] + 3 * iqr
        for t in group:
            if abs(t["amount"]) > threshold and t["row"] not in recurring_rows:
                flags.append({"kind": "outlier", "severity": "review", "title": "Unusually large transaction",
                              "detail": f"Amount exceeds the same-direction Q3 + 3 × IQR threshold ({money(threshold):,.2f}).",
                              "rows": [t["row"]]})
                tx_flags[t["row"]].append("Large amount")
    for t in tx:
        t["flags"] = tx_flags.get(t["row"], [])
    for m in monthly:
        if m["net"] < 0:
            flags.append({"kind": "cashflow", "severity": "attention", "title": f"Negative net cash flow · {m['month']}",
                          "detail": "Recorded outflows exceeded recorded inflows for this observed month.", "rows": []})
    warnings = []
    if parsed["sign_overrides"]:
        warnings.append(f"Transaction type determined direction for {parsed['sign_overrides']} row(s); amounts were normalized.")
    if missing:
        warnings.append("No records for " + ", ".join(missing) + ". Missing months are not assumed to be zero.")
    if n < 3:
        warnings.append("Fewer than three observed months: no composite review score or inflow variability is calculated.")
    warnings.append("First and last observed months may be partial; transaction dates do not prove statement completeness.")
    if not inflow or not outflow:
        warnings.append("Only one cash-flow direction is present. Check that the statement is complete.")
    # Explicit, inspectable cash-flow heuristics. Missing evidence is not a zero score.
    components = [
        {"name": "Cash-flow coverage", "weight": .4, "score": round(min(100, (inflow / outflow) * 60), 1) if outflow and inflow else None,
         "basis": "min(100, inflow ÷ outflow × 60); unavailable if either direction is absent"},
        {"name": "Positive-month share", "weight": .35, "score": round((n - negative) / n * 100, 1),
         "basis": "nonnegative observed months ÷ observed months × 100"},
        {"name": "Inflow consistency", "weight": .25, "score": round(max(0, 100 * (1 - cv)), 1) if cv is not None else None,
         "basis": "max(0, 100 × (1 − population standard deviation ÷ mean monthly inflow))"},
    ]
    eligible = n >= 3 and not missing and all(c["score"] is not None for c in components)
    score = round(sum(c["weight"] * c["score"] for c in components)) if eligible else None
    quality = {"observed_months": n, "calendar_months": end_index - start_index + 1, "missing_months": missing,
               "transaction_count": len(tx), "warnings": warnings, "date_order": parsed["date_order"],
               "sign_normalizations": parsed["sign_overrides"]}
    return {"version": "2.0", "company": company, "currency": currency, "filename": filename,
            "source_sha256": parsed["sha256"], "period": {"start": tx[0]["date"], "end": tx[-1]["date"]},
            "metrics": {"inflow": inflow, "outflow": outflow, "net": net, "cash_surplus_pct": margin,
                        "coverage_ratio": round(inflow / outflow, 3) if outflow else None,
                        "average_monthly_net": money(Decimal(str(net)) / n),
                        "negative_months": negative, "inflow_cv": round(cv, 4) if cv is not None else None},
            "review": {"score": score, "label": "Evidence incomplete" if score is None else ("Steady" if score >= 75 else "Mixed" if score >= 50 else "Needs attention"),
                       "methodology": "cashflow-review-v1", "components": components,
                       "note": "Exploratory cash-flow indicator, not a credit rating or an approval recommendation. It excludes liabilities, credit history and verified business financials."},
            "quality": quality, "monthly": monthly,
            "categories": [{"category": k, "outflow": money(v)} for k, v in sorted(categories.items(), key=lambda kv: -kv[1])],
            "recurring": sorted(recurring, key=lambda item: -item["monthly_average"]),
            "flags": flags, "flagged_transactions": len(tx_flags), "transactions": tx}


def compare_reports(current: dict, baseline: dict) -> dict:
    if current["currency"] != baseline["currency"]:
        raise StatementError("Comparison requires the same declared currency. No exchange conversion is performed.")
    if current["id"] == baseline["id"]:
        raise StatementError("Choose two different statements to compare.")
    overlap = max(current["period"]["start"], baseline["period"]["start"]) <= min(current["period"]["end"], baseline["period"]["end"])
    rows = []
    for key in ("inflow", "outflow", "net"):
        a = current["metrics"][key] / current["quality"]["observed_months"]
        b = baseline["metrics"][key] / baseline["quality"]["observed_months"]
        rows.append({"metric": key, "current": money(a), "baseline": money(b), "delta": money(a - b),
                     "change_pct": round((a - b) / abs(b) * 100, 1) if b else None})
    return {"current": current["company"], "baseline": baseline["company"], "rows": rows,
            "basis": "Average per observed month; absent months are excluded and boundary months may be partial.",
            "overlap": overlap, "note": "Statement comparison, not an industry benchmark. " + ("Periods overlap." if overlap else "Periods do not overlap.")}


def repayment(principal: float, annual_rate: float, months: int, report: dict) -> dict:
    r = annual_rate / 1200
    payment = principal / months if r == 0 else principal * r / (1 - (1 + r) ** -months)
    surplus = report["metrics"]["average_monthly_net"]
    return {"monthly_payment": money(payment), "total_interest": money(payment * months - principal),
            "observed_monthly_surplus": surplus, "remaining_after_payment": money(surplus - payment),
            "payment_coverage": round(surplus / payment, 2) if payment else None,
            "note": "Illustration assumes a fixed rate and level monthly payments. Fees, existing debt, taxes and future changes are excluded; observed net cash flow is not disposable income."}
