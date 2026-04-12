"""
Profile Agent
Analyzes company profile context: industry, age, loan size.
Returns a risk/opportunity profile score.
"""
from typing import Any, Dict

# Industry risk index (higher = riskier industry)
INDUSTRY_RISK: Dict[str, int] = {
    "Technology": 20,
    "Healthcare": 25,
    "Financial Services": 30,
    "Education": 30,
    "Manufacturing": 45,
    "Retail": 50,
    "Agriculture": 50,
    "Transportation": 52,
    "Real Estate": 58,
    "Construction": 65,
    "Other": 45,
}


def profile_agent(profile: Dict[str, Any]) -> Dict[str, Any]:
    """
    Input : { company_name, industry, years_in_operation, loan_amount }
    Output: { score, signals, metadata }
    """
    industry             = profile.get("industry", "Other")
    years                = float(profile.get("years_in_operation", 0))
    loan_amount          = float(profile.get("loan_amount", 0))

    signals = []
    metadata: Dict[str, Any] = {}

    # ── 1. Industry risk score ─────────────────────────────────────
    industry_risk = INDUSTRY_RISK.get(industry, 45)
    metadata["industry_risk"] = industry_risk

    if industry_risk >= 58:
        signals.append(
            f"{industry} industry carries elevated sector-level credit risk"
        )
    elif industry_risk <= 25:
        signals.append(f"{industry} sector demonstrates strong creditworthiness historically")

    # ── 2. Company age score ───────────────────────────────────────
    if years < 1:
        age_score = 20
        signals.append("Pre-revenue / sub-1-year company — very limited operating history")
    elif years < 2:
        age_score = 35
        signals.append("Early-stage company (< 2 years) — limited financial track record")
    elif years < 5:
        age_score = 55
        signals.append(f"Young company ({int(years)} years) — insufficient historical data for full assessment")
    elif years < 10:
        age_score = 78
        # No negative signal for established companies
    else:
        age_score = 92

    metadata["age_score"]       = age_score
    metadata["years_in_operation"] = years

    # ── 3. Loan size risk ──────────────────────────────────────────
    loan_risk_penalty = 0
    if loan_amount > 10_000_000:
        loan_risk_penalty = 18
        signals.append(
            f"Very large loan request (₹{loan_amount:,.0f}) — requires enhanced due diligence"
        )
    elif loan_amount > 5_000_000:
        loan_risk_penalty = 10
        signals.append(
            f"Large loan request (₹{loan_amount:,.0f}) — above typical SME credit threshold"
        )
    elif loan_amount > 2_000_000:
        loan_risk_penalty = 5
    else:
        signals.append("Conservative loan size — within standard SME lending range")

    metadata["loan_amount"]       = loan_amount
    metadata["loan_risk_penalty"] = loan_risk_penalty

    # ── Composite profile score ────────────────────────────────────
    # Higher score = lower risk from profile perspective
    raw = (100 - industry_risk) * 0.40 + age_score * 0.60 - loan_risk_penalty
    score = max(10.0, min(100.0, raw))

    return {
        "score":    round(score, 2),
        "signals":  signals,
        "metadata": metadata,
    }
