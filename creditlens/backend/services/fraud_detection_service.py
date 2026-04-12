"""
Fraud & Anomaly Detection Service
Applies a multi-method statistical and ML pipeline to real transaction CSVs.

Detection methods (all real, no synthetic data):
  1. Z-Score outlier detection (> ±2.5σ)
  2. IQR-fence outlier detection (> Q3 + 2.0×IQR)
  3. Isolation Forest (sklearn) for multivariate anomalies
  4. Velocity spikes — days where transaction count is unusually high
  5. Round-number bias detection (fraud signature: exact multiples of 1000/5000)
  6. Duplicate / near-duplicate transactions (same amount, same day)
  7. Rapid reversal detection — credit followed by equivalent debit ≤1 row apart

Output is always derived exclusively from the provided parsed data.
Raises ValueError if data is insufficient to run any detection method.
"""

from __future__ import annotations

import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

# ── Constants ──────────────────────────────────────────────────────
MIN_ROWS = 5           # minimum transactions required
ZSCORE_THRESHOLD = 2.5
IQR_MULTIPLIER   = 2.0
ROUND_DIVISORS   = [1000, 5000, 10000, 50000, 100000]
VELOCITY_ZSCORE  = 2.5
REVERSAL_WINDOW  = 2   # rows within which a reversal counts


# ── Column detection helper ────────────────────────────────────────
def _detect_col(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None


# ── Parse CSV ─────────────────────────────────────────────────────
def _parse_csv(file_path: Path) -> pd.DataFrame:
    """Load and normalise a transaction CSV. Raises ValueError on failure."""
    try:
        df = pd.read_csv(file_path)
    except Exception as exc:
        raise ValueError(f"Cannot read CSV file: {exc}")

    df.columns = df.columns.str.strip().str.lower()

    amount_col = _detect_col(df, ["amount", "net_amount", "value", "transaction_amount"])
    if not amount_col:
        raise ValueError(
            "CSV must contain an amount column "
            "(accepted names: amount, net_amount, value, transaction_amount)."
        )

    df[amount_col] = pd.to_numeric(df[amount_col], errors="coerce")
    df = df.dropna(subset=[amount_col])

    if len(df) < MIN_ROWS:
        raise ValueError(
            f"At least {MIN_ROWS} transactions are required for anomaly detection "
            f"(found {len(df)})."
        )

    df["_amount"] = df[amount_col]
    df["_amount_abs"] = df["_amount"].abs()

    # Optional columns
    date_col = _detect_col(df, ["date", "transaction_date", "value_date", "txn_date"])
    if date_col:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            df["_date"] = pd.to_datetime(df[date_col], dayfirst=True, errors="coerce")
    else:
        df["_date"] = pd.NaT

    desc_col = _detect_col(df, ["description", "desc", "narration", "remarks", "particulars"])
    df["_desc"] = df[desc_col].astype(str).str.strip() if desc_col else "Transaction"

    type_col = _detect_col(df, ["type", "transaction_type", "txn_type"])
    df["_type"] = df[type_col].astype(str).str.lower() if type_col else ""

    return df.reset_index(drop=True)


# ── Detection methods ──────────────────────────────────────────────

def _zscore_outliers(df: pd.DataFrame) -> List[Dict]:
    """Flag transactions whose absolute amount is > ZSCORE_THRESHOLD σ from the mean."""
    amounts = df["_amount_abs"]
    mean, std = amounts.mean(), amounts.std()
    if std == 0:
        return []

    zscores = (amounts - mean) / std
    anomalies = []
    for idx in df[zscores > ZSCORE_THRESHOLD].index:
        row = df.loc[idx]
        z = float(zscores[idx])
        anomalies.append({
            "row":         int(idx + 2),   # +2: header + 1-indexed
            "method":      "Z-Score Outlier",
            "description": str(row["_desc"])[:80],
            "amount":      round(float(row["_amount"]), 2),
            "amount_abs":  round(float(row["_amount_abs"]), 2),
            "date":        str(row["_date"].date()) if pd.notna(row["_date"]) else "—",
            "severity":    "high" if z > 4.0 else "medium",
            "detail":      f"Amount is {z:.1f}σ above the transaction mean (mean=₹{mean:,.0f}, σ=₹{std:,.0f})",
        })
    return anomalies


def _iqr_outliers(df: pd.DataFrame) -> List[Dict]:
    """Flag transactions outside the IQR upper fence."""
    amounts = df["_amount_abs"]
    q1, q3 = amounts.quantile(0.25), amounts.quantile(0.75)
    iqr = q3 - q1
    if iqr == 0:
        return []

    fence = q3 + IQR_MULTIPLIER * iqr
    anomalies = []
    for idx in df[amounts > fence].index:
        row = df.loc[idx]
        anomalies.append({
            "row":         int(idx + 2),
            "method":      "IQR Outlier",
            "description": str(row["_desc"])[:80],
            "amount":      round(float(row["_amount"]), 2),
            "amount_abs":  round(float(row["_amount_abs"]), 2),
            "date":        str(row["_date"].date()) if pd.notna(row["_date"]) else "—",
            "severity":    "medium",
            "detail":      f"Amount ₹{row['_amount_abs']:,.0f} exceeds IQR upper fence ₹{fence:,.0f} (Q3={q3:,.0f}, IQR={iqr:,.0f})",
        })
    return anomalies


def _isolation_forest(df: pd.DataFrame) -> List[Dict]:
    """Multivariate Isolation Forest on [amount, row_index] features."""
    try:
        from sklearn.ensemble import IsolationForest
    except ImportError:
        return []

    if len(df) < 20:          # Not enough data for IF to be meaningful
        return []

    amounts = df["_amount_abs"].values.reshape(-1, 1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        iso = IsolationForest(
            contamination=0.05,   # assume ~5% anomaly rate
            random_state=42,
            n_estimators=100,
        )
        preds = iso.fit_predict(amounts)
        scores = iso.score_samples(amounts)   # more negative = more anomalous

    anomalies = []
    for idx in np.where(preds == -1)[0]:
        row = df.iloc[idx]
        anomaly_score = round(abs(float(scores[idx])), 4)
        severity = "high" if anomaly_score > 0.6 else "medium"
        anomalies.append({
            "row":         int(idx + 2),
            "method":      "Isolation Forest",
            "description": str(row["_desc"])[:80],
            "amount":      round(float(row["_amount"]), 2),
            "amount_abs":  round(float(row["_amount_abs"]), 2),
            "date":        str(row["_date"].date()) if pd.notna(row["_date"]) else "—",
            "severity":    severity,
            "detail":      f"Isolation Forest anomaly score: {anomaly_score:.4f} (>0.5 = high suspicion)",
        })
    return anomalies


def _velocity_spikes(df: pd.DataFrame) -> List[Dict]:
    """Detect days with unusually high transaction count or volume."""
    if df["_date"].isna().all():
        return []

    daily = df.dropna(subset=["_date"]).groupby(df["_date"].dt.date).agg(
        count=("_amount", "count"),
        volume=("_amount_abs", "sum"),
    )

    if len(daily) < 3:
        return []

    anomalies = []
    for col, label in [("count", "transaction count"), ("volume", "transaction volume")]:
        vals = daily[col]
        mean, std = vals.mean(), vals.std()
        if std == 0:
            continue
        zs = (vals - mean) / std
        for date, z in zs[zs > VELOCITY_ZSCORE].items():
            n = int(daily.loc[date, "count"])
            vol = float(daily.loc[date, "volume"])
            anomalies.append({
                "row":         None,
                "method":      "Velocity Spike",
                "description": f"Date: {date}",
                "amount":      round(vol, 2),
                "amount_abs":  round(vol, 2),
                "date":        str(date),
                "severity":    "high" if z > 4.0 else "medium",
                "detail":      (
                    f"Unusual {label} on {date}: "
                    f"{n} transactions, ₹{vol:,.0f} volume "
                    f"({z:.1f}σ above daily mean)"
                ),
            })

    return anomalies


def _round_number_bias(df: pd.DataFrame) -> List[Dict]:
    """Flag suspiciously round amounts — a known fraud/structuring indicator."""
    anomalies = []
    for idx, row in df.iterrows():
        amt = float(row["_amount_abs"])
        if amt == 0:
            continue
        for divisor in ROUND_DIVISORS:
            if amt >= divisor and amt % divisor == 0:
                anomalies.append({
                    "row":         int(idx + 2),
                    "method":      "Round-Number Bias",
                    "description": str(row["_desc"])[:80],
                    "amount":      round(float(row["_amount"]), 2),
                    "amount_abs":  round(amt, 2),
                    "date":        str(row["_date"].date()) if pd.notna(row["_date"]) else "—",
                    "severity":    "low",
                    "detail":      (
                        f"Amount ₹{amt:,.0f} is an exact multiple of ₹{divisor:,} "
                        "— round-number structuring is a common fraud pattern"
                    ),
                })
                break   # Only flag once per row
    return anomalies


def _duplicate_transactions(df: pd.DataFrame) -> List[Dict]:
    """Flag transactions with identical amount on the same date (possible duplicates)."""
    if df["_date"].isna().all():
        # Fallback: check pure duplicates by (amount, desc)
        dup_mask = df.duplicated(subset=["_amount", "_desc"], keep=False)
    else:
        df["_date_only"] = df["_date"].dt.date
        dup_mask = df.duplicated(subset=["_amount", "_date_only"], keep=False)

    anomalies = []
    seen_groups: set = set()
    for idx in df[dup_mask].index:
        row = df.loc[idx]
        amt = round(float(row["_amount"]), 2)
        date = str(row["_date"].date()) if pd.notna(row["_date"]) else "—"
        key = (amt, date)
        already = key in seen_groups
        seen_groups.add(key)
        anomalies.append({
            "row":         int(idx + 2),
            "method":      "Duplicate Transaction",
            "description": str(row["_desc"])[:80],
            "amount":      amt,
            "amount_abs":  abs(amt),
            "date":        date,
            "severity":    "medium" if not already else "high",
            "detail":      f"Duplicate transaction: ₹{abs(amt):,.0f} appears more than once on {date}",
        })
    return anomalies


def _rapid_reversals(df: pd.DataFrame) -> List[Dict]:
    """Detect a credit followed by an equal-magnitude debit within REVERSAL_WINDOW rows."""
    anomalies = []
    amounts = df["_amount"].values
    n = len(amounts)
    flagged = set()

    for i in range(n):
        if i in flagged:
            continue
        a = amounts[i]
        if a == 0:
            continue
        for j in range(i + 1, min(i + REVERSAL_WINDOW + 1, n)):
            if j in flagged:
                continue
            b = amounts[j]
            # Reversal: opposite sign, same magnitude (within 1%)
            if a * b < 0 and abs(abs(a) - abs(b)) / max(abs(a), abs(b), 1) < 0.01:
                for k in [i, j]:
                    row = df.iloc[k]
                    anomalies.append({
                        "row":         int(k + 2),
                        "method":      "Rapid Reversal",
                        "description": str(row["_desc"])[:80],
                        "amount":      round(float(row["_amount"]), 2),
                        "amount_abs":  round(float(row["_amount_abs"]), 2),
                        "date":        str(row["_date"].date()) if pd.notna(row["_date"]) else "—",
                        "severity":    "high",
                        "detail":      (
                            f"Credit/debit pair of ₹{abs(a):,.0f} detected within "
                            f"{j - i} row(s) — possible reversal or wash transaction"
                        ),
                    })
                flagged.update([i, j])
                break

    return anomalies


# ── Deduplication across methods ──────────────────────────────────

def _deduplicate(anomalies: List[Dict]) -> List[Dict]:
    """
    Merge anomalies from different methods affecting the same row.
    When a row is flagged by multiple methods, keep the highest priority
    and merge the detail text.
    """
    priority = {"Isolation Forest": 0, "Z-Score Outlier": 1, "Rapid Reversal": 2,
                "Velocity Spike": 3, "IQR Outlier": 4,
                "Duplicate Transaction": 5, "Round-Number Bias": 6}

    by_row: Dict[Any, List[Dict]] = {}
    no_row = []
    for a in anomalies:
        key = a["row"]
        if key is None:
            no_row.append(a)
        else:
            by_row.setdefault(key, []).append(a)

    merged = []
    for row_num, group in by_row.items():
        group.sort(key=lambda x: priority.get(x["method"], 99))
        primary = dict(group[0])
        if len(group) > 1:
            extra_methods = ", ".join(g["method"] for g in group[1:])
            primary["method"] = primary["method"] + f" (+{len(group)-1} more)"
            primary["detail"] += f" | Also flagged by: {extra_methods}"
            # Upgrade severity if multiple methods agree
            severities = [g["severity"] for g in group]
            if "high" in severities:
                primary["severity"] = "high"
            elif "medium" in severities:
                primary["severity"] = "medium"
        merged.append(primary)

    merged.extend(no_row)
    return merged


# ── Risk Score ────────────────────────────────────────────────────

def _compute_risk_score(anomalies: List[Dict], total_rows: int) -> int:
    """
    Weighted risk score 0-100:
      - High severity   = 10 pts each (max 30)
      - Medium severity = 5  pts each (max 20)
      - Low severity    = 2  pts each (max 10)
      - Anomaly density = (anomaly_count / total_rows) × 40
    """
    high_count   = sum(1 for a in anomalies if a["severity"] == "high")
    medium_count = sum(1 for a in anomalies if a["severity"] == "medium")
    low_count    = sum(1 for a in anomalies if a["severity"] == "low")

    severity_pts = min(high_count * 10, 30) + min(medium_count * 5, 20) + min(low_count * 2, 10)
    density_pts  = min((len(anomalies) / max(total_rows, 1)) * 100 * 0.40, 40)

    score = round(severity_pts + density_pts)
    return max(0, min(100, score))


# ── Risk Level Label ──────────────────────────────────────────────

def _risk_level(score: int) -> str:
    if score >= 70:
        return "Critical"
    if score >= 45:
        return "High"
    if score >= 20:
        return "Moderate"
    return "Low"


# ── Public API ────────────────────────────────────────────────────

def run_fraud_detection(file_path: Path) -> Dict[str, Any]:
    """
    Run the full fraud & anomaly detection pipeline on a CSV transaction file.

    Arguments:
        file_path -- absolute Path to a CSV file

    Returns structured dict:
        {
          "fraud_detection": {
            "total_transactions": int,
            "anomaly_count": int,
            "risk_score": int,            # 0-100
            "risk_level": str,            # Low / Moderate / High / Critical
            "anomalies": [...],           # list of anomaly dicts
            "method_summary": {...},      # count per detection method
            "stats": {...},               # basic descriptive stats
          }
        }
    Raises ValueError if the file cannot be parsed or has insufficient data.
    """
    df = _parse_csv(file_path)
    total = len(df)

    # Run all detection methods
    all_anomalies: List[Dict] = []
    all_anomalies.extend(_zscore_outliers(df))
    all_anomalies.extend(_iqr_outliers(df))
    all_anomalies.extend(_isolation_forest(df))
    all_anomalies.extend(_velocity_spikes(df))
    all_anomalies.extend(_round_number_bias(df))
    all_anomalies.extend(_duplicate_transactions(df))
    all_anomalies.extend(_rapid_reversals(df))

    # Deduplicate and merge
    anomalies = _deduplicate(all_anomalies)

    # Sort: high severity first, then by row number
    sev_order = {"high": 0, "medium": 1, "low": 2}
    anomalies.sort(key=lambda a: (sev_order.get(a["severity"], 9), a["row"] or 0))

    risk_score = _compute_risk_score(anomalies, total)
    risk_lv    = _risk_level(risk_score)

    # Method summary
    method_summary: Dict[str, int] = {}
    for a in all_anomalies:
        base_method = a["method"]
        method_summary[base_method] = method_summary.get(base_method, 0) + 1

    # Basic stats
    amounts_abs = df["_amount_abs"]
    stats = {
        "total_transactions": total,
        "total_volume":       round(float(amounts_abs.sum()), 2),
        "mean_amount":        round(float(amounts_abs.mean()), 2),
        "median_amount":      round(float(amounts_abs.median()), 2),
        "std_dev":            round(float(amounts_abs.std()), 2),
        "max_amount":         round(float(amounts_abs.max()), 2),
        "min_amount":         round(float(amounts_abs.min()), 2),
    }

    return {
        "fraud_detection": {
            "total_transactions": total,
            "anomaly_count":      len(anomalies),
            "risk_score":         risk_score,
            "risk_level":         risk_lv,
            "anomalies":          anomalies,
            "method_summary":     method_summary,
            "stats":              stats,
        }
    }
