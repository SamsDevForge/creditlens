"""
Explanation Agent
Generates a natural-language credit analysis report using template-based NLG.
No API key required — ready to swap in an LLM call later.
"""
from typing import Any, Dict


def explanation_agent(
    profile_result:   Dict[str, Any],
    financial_result: Dict[str, Any],
    cashflow_result:  Dict[str, Any],
    risk_result:      Dict[str, Any],
    scoring_result:   Dict[str, Any],
    profile:          Dict[str, Any],
) -> str:
    """
    Returns a multi-paragraph natural-language explanation string.
    """
    company      = profile.get("company_name", "The company")
    industry     = profile.get("industry", "the sector")
    years        = int(profile.get("years_in_operation", 0))
    loan_amount  = float(profile.get("loan_amount", 0))

    credit_score = scoring_result["credit_score"]
    trust_score  = scoring_result["trust_score"]
    risk_level   = scoring_result["risk_level"]

    breakdown = scoring_result.get("breakdown", {})
    f_score   = breakdown.get("financial_score", 50)
    c_score   = breakdown.get("cashflow_score", 50)
    r_score   = breakdown.get("risk_score", 50)

    paras = []

    # ── Paragraph 1: Summary ──────────────────────────────────────
    sentiment_phrase = _sentiment(credit_score)
    age_phrase = (
        f"with {years} years of operating history" if years >= 2
        else "as an early-stage company"
    )

    paras.append(
        f"{company} {age_phrase} in the {industry} sector {sentiment_phrase}, "
        f"achieving a composite credit score of {credit_score}/100 and a data trust "
        f"score of {trust_score}/100. The overall risk classification is "
        f"<strong>{risk_level} Risk</strong>."
    )

    # ── Paragraph 2: Financial & Cash Flow ────────────────────────
    financial_sigs = _pick_signals(financial_result.get("signals", []), 2)
    cashflow_sigs  = _pick_signals(cashflow_result.get("signals", []), 2)

    if financial_sigs or cashflow_sigs:
        fin_text = "; ".join(financial_sigs) if financial_sigs else None
        cf_text  = "; ".join(cashflow_sigs)  if cashflow_sigs  else None

        parts = []
        if fin_text:
            parts.append(f"On the financial health front: {fin_text}")
        if cf_text:
            parts.append(f"Cash flow analysis reveals: {cf_text}")

        if parts:
            paras.append(" ".join(parts) + ".")

    # ── Paragraph 3: Risk Highlights ─────────────────────────────
    risk_sigs = _pick_signals(risk_result.get("signals", []), 3)
    if risk_sigs:
        paras.append(
            "Key risk indicators identified during the analysis: "
            + "; ".join(risk_sigs) + "."
        )
    elif r_score >= 70:
        paras.append(
            "No significant anomalies or fraud indicators were detected in the "
            "transaction data — the risk profile is within acceptable parameters."
        )

    # ── Paragraph 4: Score Breakdown ─────────────────────────────
    paras.append(
        f"Score breakdown: Financial Health {f_score:.0f}/100 | "
        f"Cash Flow Stability {c_score:.0f}/100 | "
        f"Risk Profile {r_score:.0f}/100."
    )

    # ── Paragraph 5: Recommendation ──────────────────────────────
    paras.append(_recommendation(credit_score, loan_amount, risk_level))

    return "\n\n".join(paras)


# ──────────────────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────────────────
def _sentiment(score: int) -> str:
    if score >= 80:
        return "demonstrates strong creditworthiness"
    if score >= 70:
        return "shows solid financial standing with manageable risk"
    if score >= 55:
        return "presents moderate creditworthiness with some risk factors"
    if score >= 40:
        return "presents elevated credit risk requiring careful evaluation"
    return "exhibits significant credit risk — detailed due diligence is strongly advised"


def _recommendation(score: int, loan_amount: float, risk_level: str) -> str:
    loan_str = f"₹{loan_amount:,.0f}"
    if score >= 75:
        return (
            f"<strong>Recommendation:</strong> The requested credit facility of {loan_str} "
            f"can be considered for approval with standard terms and quarterly monitoring."
        )
    if score >= 60:
        return (
            f"<strong>Recommendation:</strong> Proceed with caution for the {loan_str} facility. "
            "Consider enhanced covenants, reduced initial disbursement, or additional collateral "
            "to mitigate identified risk factors."
        )
    if score >= 45:
        return (
            f"<strong>Recommendation:</strong> High-risk profile for the {loan_str} request. "
            "Reduce loan exposure, require strong collateral, and conduct a physical audit "
            "before approval."
        )
    return (
        f"<strong>Recommendation:</strong> Decline or defer the {loan_str} credit request "
        "pending significant improvement in financial indicators and resolution of identified "
        "anomalies."
    )


def _pick_signals(signals: list, n: int) -> list:
    """Return up to n non-trivial signals."""
    filtered = [
        s for s in signals
        if "uploaded" not in s.lower()
        and "score:" not in s.lower()
        and "chart" not in s.lower()
    ]
    return filtered[:n]
