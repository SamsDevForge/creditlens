"""
Risk Agent
Detects anomalies, spikes, and risk patterns using statistical analysis.
Uses Z-score and IQR outlier detection.
"""
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd


def risk_agent(
    file_path: Optional[Path],
    file_type: Optional[str],
    financial_result: Dict[str, Any],
    cashflow_result: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Input : file_path, file_type, outputs from financial + cashflow agents
    Output: { score, signals, metadata }
    """
    signals  = []
    metadata: Dict[str, Any] = {}

    # Run file-based anomaly detection if CSV available
    if file_path and file_type == "csv":
        _detect_csv_anomalies(file_path, signals, metadata)

    # Cross-agent risk evaluation
    _evaluate_cross_signals(financial_result, cashflow_result, signals, metadata)

    # ── Composite risk score ───────────────────────────────────────
    # Risk score here = creditworthiness from risk perspective
    # Fewer anomalies = higher score
    anomaly_count = metadata.get("anomaly_count", 0)
    neg_months    = cashflow_result.get("metadata", {}).get("monthly_nets", [])
    neg_count     = sum(1 for n in neg_months if n < 0)

    base_risk_score = 75.0
    base_risk_score -= anomaly_count * 12    # each anomaly is significant
    base_risk_score -= neg_count * 6         # each negative month deducts

    # Financial health signal
    f_score = financial_result.get("score")
    if f_score is None:
        f_score = 50
        
    if f_score < 40:
        base_risk_score -= 12
        signals.append("Financial health indicators below acceptable threshold")
    elif f_score < 55:
        base_risk_score -= 6

    # Cashflow signal
    c_score = cashflow_result.get("score")
    if c_score is None:
        c_score = 50
        
    if c_score < 40:
        base_risk_score -= 10

    score = max(10.0, min(100.0, base_risk_score))

    return {
        "score":    round(score, 2),
        "signals":  signals,
        "metadata": metadata,
    }


# ──────────────────────────────────────────────────────────────────
def _detect_csv_anomalies(
    file_path: Path,
    signals: list,
    metadata: dict,
) -> None:
    """Z-score + IQR anomaly detection on transaction amounts."""
    try:
        df = pd.read_csv(file_path)
        df.columns = df.columns.str.strip().str.lower()
    except Exception:
        return

    amount_col = _detect_col(df, ["amount", "net_amount", "value", "transaction_amount"])
    if not amount_col:
        return

    df[amount_col] = pd.to_numeric(df[amount_col], errors="coerce").fillna(0)
    amounts = df[amount_col].abs()

    if len(amounts) < 5:
        return

    # Z-score detection
    mean  = amounts.mean()
    std   = amounts.std()
    if std == 0:
        return

    z_scores = (amounts - mean) / std
    anomaly_mask = z_scores > 2.5

    n_anomalies = int(anomaly_mask.sum())
    metadata["anomaly_count"]   = n_anomalies
    metadata["anomaly_indices"] = anomaly_mask[anomaly_mask].index.tolist()
    metadata["mean_txn"]        = round(float(mean), 2)
    metadata["std_txn"]         = round(float(std), 2)

    if n_anomalies > 0:
        anomaly_rows = df[anomaly_mask]
        # Description column
        desc_col = _detect_col(df, ["description", "desc", "narration", "remarks"])
        for _, row in anomaly_rows.iterrows():
            amt = abs(row[amount_col])
            desc = row[desc_col] if desc_col else "Transaction"
            signals.append(
                f"Anomaly detected: {desc[:60]} — ₹{amt:,.0f} "
                f"({((amt - mean) / std):.1f}σ above mean)"
            )

    # IQR outlier check (second method for confirmation)
    q1, q3 = amounts.quantile(0.25), amounts.quantile(0.75)
    iqr     = q3 - q1
    upper   = q3 + 3 * iqr

    iqr_outliers = int((amounts > upper).sum())
    if iqr_outliers > 0 and n_anomalies == 0:
        signals.append(
            f"{iqr_outliers} transaction(s) identified as statistical outliers (IQR method)"
        )
        metadata["anomaly_count"] = iqr_outliers


# ──────────────────────────────────────────────────────────────────
def _evaluate_cross_signals(
    financial_result: Dict,
    cashflow_result: Dict,
    signals: list,
    metadata: dict,
) -> None:
    """Synthesize risk signals from cross-agent data."""
    # Liquidity from financial agent
    liq = financial_result.get("metadata", {}).get("liquidity_ratio", 1.0)
    if liq < 1.0:
        signals.append(
            f"Critical: Liquidity ratio ({liq:.2f}) below 1.0 — company cannot cover short-term obligations"
        )
    elif liq < 1.2:
        signals.append(
            f"Liquidity ratio ({liq:.2f}) is tight — limited buffer for unexpected expenses"
        )

    # Expense ratio
    exp = financial_result.get("metadata", {}).get("expense_ratio", 0.8)
    if exp > 0.95:
        signals.append(
            f"Expense ratio ({exp:.0%}) leaves virtually no profit margin"
        )

    # Cashflow CV (volatility)
    cv = cashflow_result.get("metadata", {}).get("inflow_cv", 0)
    if cv > 0.6:
        signals.append(
            "Severely irregular cash inflows — possible undisclosed revenue disruptions"
        )

    # Trend
    trend = cashflow_result.get("metadata", {}).get("trend_pct", 0)
    if trend < -30:
        signals.append(
            "Accelerating cash flow deterioration detected in recent months"
        )

    if not signals:
        metadata["no_major_risks"] = True


# ──────────────────────────────────────────────────────────────────
def _detect_col(df: pd.DataFrame, candidates: list) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None
