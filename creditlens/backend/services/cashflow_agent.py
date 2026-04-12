"""
Cash Flow Agent
Analyzes month-by-month cash flow patterns from transaction CSV.
Detects consistency, trend, and generates chart data.
"""
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


def cashflow_agent(
    file_path: Optional[Path],
    file_type: Optional[str],
) -> Dict[str, Any]:
    """
    Input : file_path, file_type
    Output: { score, signals, metadata }
           metadata includes chart_data for frontend
    """
    signals  = []
    metadata: Dict[str, Any] = {}

    if file_path and file_type == "csv":
        return _analyze_cashflow_csv(file_path, signals, metadata)
    else:
        return _empty_cashflow(signals, metadata)


# ──────────────────────────────────────────────────────────────────
def _analyze_cashflow_csv(
    file_path: Path,
    signals: list,
    metadata: dict,
) -> Dict[str, Any]:
    try:
        df = pd.read_csv(file_path, parse_dates=False)
        df.columns = df.columns.str.strip().str.lower()
    except Exception:
        return _empty_cashflow(signals, metadata)

    # Detect columns
    date_col   = _detect_col(df, ["date", "transaction_date", "value_date", "txn_date"])
    amount_col = _detect_col(df, ["amount", "net_amount", "value", "transaction_amount"])
    type_col   = _detect_col(df, ["type", "transaction_type", "txn_type"])

    if not date_col or not amount_col:
        return _empty_cashflow(signals, metadata)

    # Parse dates
    try:
        df[date_col] = pd.to_datetime(df[date_col], dayfirst=True, infer_datetime_format=True)
    except Exception:
        return _empty_cashflow(signals, metadata)

    df[amount_col] = pd.to_numeric(df[amount_col], errors="coerce").fillna(0)
    df["month"]    = df[date_col].dt.to_period("M")

    # Separate inflows and outflows
    if type_col:
        df["is_credit"] = df[type_col].str.lower().str.contains(
            "credit|inflow|income|revenue", na=False
        )
        df["inflow"]  = np.where(df["is_credit"],  df[amount_col], 0.0)
        df["outflow"] = np.where(~df["is_credit"], df[amount_col], 0.0)
    else:
        df["inflow"]  = df[amount_col].clip(lower=0)
        df["outflow"] = (-df[amount_col]).clip(lower=0)

    # Monthly aggregation
    monthly = (
        df.groupby("month")
        .agg(inflow=("inflow", "sum"), outflow=("outflow", "sum"))
        .reset_index()
        .sort_values("month")
    )
    monthly["net"] = monthly["inflow"] - monthly["outflow"]

    labels  = [str(m) for m in monthly["month"]]
    inflows  = monthly["inflow"].round(2).tolist()
    outflows = monthly["outflow"].round(2).tolist()
    nets     = monthly["net"].round(2).tolist()

    # Store chart data
    metadata["chart_data"] = {
        "labels":  labels,
        "inflow":  inflows,
        "outflow": outflows,
    }
    metadata["monthly_nets"] = nets

    # ── Signals from monthly analysis ─────────────────────────────

    # 1. Negative net months
    neg_months = sum(1 for n in nets if n < 0)
    if neg_months > 0:
        signals.append(
            f"Negative net cash flow in {neg_months} month(s) — expenses exceeded income"
        )

    # 2. Revenue volatility
    if len(inflows) >= 3:
        inflow_std  = float(np.std(inflows))
        inflow_mean = float(np.mean(inflows))
        cv = inflow_std / inflow_mean if inflow_mean > 0 else 0
        metadata["inflow_cv"] = round(cv, 3)

        if cv > 0.50:
            signals.append(
                f"High cash inflow volatility (CV={cv:.2f}) — inconsistent revenue stream"
            )
        elif cv > 0.30:
            signals.append(
                f"Moderate inflow variability (CV={cv:.2f}) — revenue fluctuations observed"
            )
        else:
            signals.append("Stable monthly cash inflows — consistent revenue pattern")

    # 3. Trend direction (first half vs second half)
    if len(nets) >= 4:
        half = len(nets) // 2
        first_half_avg  = np.mean(nets[:half])
        second_half_avg = np.mean(nets[half:])
        trend_pct = (
            (second_half_avg - first_half_avg) / abs(first_half_avg) * 100
            if first_half_avg != 0 else 0
        )
        metadata["trend_pct"] = round(float(trend_pct), 1)

        if trend_pct < -20:
            signals.append(
                f"Declining cash flow trend ({trend_pct:.0f}% deterioration in second period)"
            )
        elif trend_pct > 20:
            signals.append(
                f"Improving cash flow trend (+{trend_pct:.0f}% growth in second period)"
            )

    # ── Score calculation ──────────────────────────────────────────
    base_score = 65.0
    n = len(nets)

    if n > 0:
        neg_pct = neg_months / n
        base_score -= neg_pct * 40          # penalize negative months

    cv_val = metadata.get("inflow_cv", 0)
    base_score -= min(cv_val * 20, 15)      # penalize high volatility

    trend = metadata.get("trend_pct", 0)
    if trend > 20:
        base_score += 10
    elif trend < -20:
        base_score -= 10

    score = max(10.0, min(100.0, base_score))

    return {
        "score":    round(score, 2),
        "signals":  signals,
        "metadata": metadata,
    }


# ──────────────────────────────────────────────────────────────────
# ──────────────────────────────────────────────────────────────────
def _empty_cashflow(signals: list, metadata: dict) -> Dict[str, Any]:
    """Graceful failure when NO real transactions are available to parse."""
    signals.append("No specific transactional ledger uploaded. Cannot perform granular monthly cashflow variance tests.")
    return {
        "score":    None,
        "signals":  signals,
        "metadata": metadata,
    }


# ──────────────────────────────────────────────────────────────────
def _detect_col(df: pd.DataFrame, candidates: list) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None
