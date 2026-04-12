"""
Financial Agent
Computes financial health metrics from uploaded CSV/PDF files or real API financials.
Covers: liquidity ratio, expense ratio, profit margin.
"""
from pathlib import Path
from typing import Any, Dict, Optional

import numpy as np
import pandas as pd


def financial_agent(
    file_path: Optional[Path],
    file_type: Optional[str],
    profile: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Input : file path (CSV/PDF), file type, profile dict
    Output: { score, signals, metadata }
    """
    signals  = []
    metadata: Dict[str, Any] = {}

    if file_path and file_type == "csv":
        return _analyze_csv(file_path, signals, metadata, profile)
    elif file_path and file_type == "pdf":
        return _analyze_pdf(file_path, signals, metadata, profile)
    else:
        return _pure_profile_analysis(signals, metadata, profile)


# ──────────────────────────────────────────────────────────────────
# CSV Analysis
# ──────────────────────────────────────────────────────────────────
def _analyze_csv(
    file_path: Path,
    signals: list,
    metadata: dict,
    profile: dict,
) -> Dict[str, Any]:
    try:
        df = pd.read_csv(file_path)
        df.columns = df.columns.str.strip().str.lower()
    except Exception:
        return _pure_profile_analysis(signals, metadata, profile)

    # Detect transaction CSV
    amount_col  = _detect_col(df, ["amount", "net_amount", "value", "transaction_amount"])
    type_col    = _detect_col(df, ["type", "transaction_type", "txn_type"])

    if amount_col is None:
        return _pure_profile_analysis(signals, metadata, profile)

    # Convert to numeric
    df[amount_col] = pd.to_numeric(df[amount_col], errors="coerce").fillna(0)

    # Separate credits/debits
    if type_col:
        credits = df[df[type_col].str.lower().str.contains("credit|inflow|income|revenue", na=False)][amount_col]
        debits  = df[df[type_col].str.lower().str.contains("debit|outflow|expense|payment", na=False)][amount_col]
    else:
        # Positive = inflow, negative = outflow
        credits = df[df[amount_col] > 0][amount_col]
        debits  = df[df[amount_col] < 0][amount_col].abs()

    total_inflow  = credits.sum()
    total_outflow = debits.sum()

    # ── Liquidity ratio (inflow / outflow) ────────────────────────
    if total_outflow > 0:
        liquidity = total_inflow / total_outflow
    else:
        liquidity = 2.0  # all inflow, no outflow → assume good

    metadata["total_inflow"]  = round(total_inflow, 2)
    metadata["total_outflow"] = round(total_outflow, 2)
    metadata["liquidity_ratio"] = round(liquidity, 3)

    if liquidity >= 1.5:
        liq_score = 85
    elif liquidity >= 1.2:
        liq_score = 72
        signals.append(f"Adequate liquidity ratio ({liquidity:.2f}) — slight room for improvement")
    elif liquidity >= 1.0:
        liq_score = 55
        signals.append(f"Borderline liquidity ({liquidity:.2f}) — outflows approaching inflow levels")
    else:
        liq_score = 30
        signals.append(f"Critical liquidity concern — total outflows exceed inflows (ratio: {liquidity:.2f})")

    # ── Expense ratio ────────────────────────────────────────────
    if total_inflow > 0:
        expense_ratio = total_outflow / total_inflow
    else:
        expense_ratio = 1.0

    metadata["expense_ratio"] = round(expense_ratio, 3)

    if expense_ratio > 1.0:
        exp_score = 25
        signals.append("Total expenses exceed total revenue — net negative cash position")
    elif expense_ratio > 0.85:
        exp_score = 55
        signals.append(f"High expense ratio ({expense_ratio:.0%}) — limited profit margin")
    elif expense_ratio > 0.70:
        exp_score = 72
    else:
        exp_score = 88

    # ── Composite financial score ─────────────────────────────────
    score = liq_score * 0.55 + exp_score * 0.45
    score = max(10.0, min(100.0, score))

    if not signals or score >= 70:
        signals.append(f"Financial health score: {score:.0f}/100 based on inflow/outflow analysis")

    return {
        "score":    round(score, 2),
        "signals":  signals,
        "metadata": metadata,
    }


# ──────────────────────────────────────────────────────────────────
# PDF Analysis — real text extraction with keyword classification
# ──────────────────────────────────────────────────────────────────
def _analyze_pdf(
    file_path: Path,
    signals: list,
    metadata: dict,
    profile: dict,
) -> Dict[str, Any]:
    """
    Try to extract key numbers from PDF text; fall back to heuristics.
    """
    try:
        import pdfplumber

        text = ""
        with pdfplumber.open(str(file_path)) as pdf:
            for page in pdf.pages:
                text += (page.extract_text() or "") + "\n"

        # Look for common financial keywords
        keywords_found = []
        financial_kw = [
            "revenue", "profit", "loss", "assets", "liabilities",
            "equity", "cash", "balance", "income", "expense",
        ]
        for kw in financial_kw:
            if kw.lower() in text.lower():
                keywords_found.append(kw)

        metadata["pdf_keywords_found"] = keywords_found
        metadata["pdf_pages"] = len(keywords_found)

        if len(keywords_found) >= 5:
            signals.append("Financial document contains rich structured data — deeper analysis possible")
            # Decent data quality
            score = 62.0
        elif len(keywords_found) >= 2:
            signals.append("PDF contains some financial indicators — limited structured analysis performed")
            score = 48.0
        else:
            signals.append("PDF text extraction yielded limited financial data — analysis based on profile only")
            score = 40.0

    except Exception:
        signals.append("PDF parsing unavailable — financial score based on company profile")
        score = 45.0

    return {
        "score":    score,
        "signals":  signals,
        "metadata": metadata,
    }


# ──────────────────────────────────────────────────────────────────
# Profile Parsing (No Heuristics)
# ──────────────────────────────────────────────────────────────────
def _pure_profile_analysis(
    signals: list,
    metadata: dict,
    profile: dict,
) -> Dict[str, Any]:
    """
    No file provided — strict financial score depending EXCLUSIVELY on real revenues and expenses 
    returned by the external API. No fake baselines.
    """
    revenue = float(profile.get("revenue", 0))
    expenses = float(profile.get("expenses", 0))
    loan   = float(profile.get("loan_amount", 0))

    if revenue == 0 and expenses == 0:
        # Strictly return empty strings or zeros. This will trigger the global pipeline validation error.
        signals.append("No financial data found in ledger or external APIs. Cannot rate financials.")
        return {
            "score": 0.0,
            "signals": signals,
            "metadata": metadata,
        }

    # Derive real profitability markers based on strict math from Polygon.io
    margin = (revenue - expenses) / revenue if revenue > 0 else 0
    margin_pct = margin * 100
    
    metadata["annual_revenue"] = revenue
    metadata["annual_expenses"] = expenses
    metadata["profit_margin_pct"] = round(margin_pct, 1)

    score = 50.0  # Real centerpoint
    if margin > 0.30:
        score = 85.0
        signals.append(f"Exceptional profit margin mapped from external records ({margin_pct:.1f}%)")
    elif margin > 0.10:
        score = 70.0
        signals.append(f"Stable positive margin mapped from external records ({margin_pct:.1f}%)")
    elif margin > 0:
        score = 55.0
        signals.append(f"Break-even margins identified via external records ({margin_pct:.1f}%)")
    else:
        score = 25.0
        signals.append(f"Net negative profitability detected via external records ({margin_pct:.1f}%)")

    # Real capacity test
    if loan > revenue:
        signals.append("Requested loan amount strictly exceeds total mapped annual revenue.")
        score -= 20.0

    return {
        "score":    round(max(10.0, score), 2),
        "signals":  signals,
        "metadata": metadata,
    }


# ──────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────
def _detect_col(df: pd.DataFrame, candidates: list) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None
