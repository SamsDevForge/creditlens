"""
Scoring Agent
Aggregates all sub-agent outputs into final credit_score, trust_score, risk_level.
"""
from typing import Any, Dict


# Agent weights (must sum to 1.0)
WEIGHTS = {
    "profile":   0.15,
    "financial": 0.30,
    "cashflow":  0.30,
    "risk":      0.25,
}


def scoring_agent(
    profile_result:   Dict[str, Any],
    financial_result: Dict[str, Any],
    cashflow_result:  Dict[str, Any],
    risk_result:      Dict[str, Any],
) -> Dict[str, Any]:
    """
    Compute weighted credit_score, trust_score, and risk_level.
    """
    p_score = profile_result.get("score")
    f_score = financial_result.get("score")
    c_score = cashflow_result.get("score")
    r_score = risk_result.get("score")

    raw_score = 0.0
    total_weight = 0.0

    if p_score is not None:
        raw_score += float(p_score) * WEIGHTS["profile"]
        total_weight += WEIGHTS["profile"]
    if f_score is not None:
        raw_score += float(f_score) * WEIGHTS["financial"]
        total_weight += WEIGHTS["financial"]
    if c_score is not None:
        raw_score += float(c_score) * WEIGHTS["cashflow"]
        total_weight += WEIGHTS["cashflow"]
    if r_score is not None:
        raw_score += float(r_score) * WEIGHTS["risk"]
        total_weight += WEIGHTS["risk"]

    if total_weight > 0:
        credit_score = raw_score / total_weight
    else:
        credit_score = 0.0

    credit_score = max(1, min(100, round(credit_score)))

    # ── Trust Score (data quality + consistency) ──────────────────
    # Reward for having a file uploaded and consistent signals
    data_bonus     = 10 if financial_result.get("metadata", {}).get("total_inflow") else 0
    anomaly_count  = risk_result.get("metadata", {}).get("anomaly_count", 0)
    anomaly_penalty = min(anomaly_count * 8, 25)

    # Trust is based on consistency between scores
    valid_scores = [float(s) for s in [p_score, f_score, c_score, r_score] if s is not None]
    if valid_scores:
        score_spread = max(valid_scores) - min(valid_scores)
        consistency_bonus = max(0, 15 - score_spread * 0.2)
    else:
        consistency_bonus = 0

    trust_score = min(100, max(1, round(
        credit_score * 0.70
        + consistency_bonus
        + data_bonus
        - anomaly_penalty
    )))

    # ── Risk Level ─────────────────────────────────────────────────
    if credit_score >= 70:
        risk_level = "Low"
    elif credit_score >= 50:
        risk_level = "Moderate"
    else:
        risk_level = "High"

    return {
        "credit_score": credit_score,
        "trust_score":  trust_score,
        "risk_level":   risk_level,
        "breakdown": {
            "profile_score":   round(float(p_score), 1) if p_score is not None else 0,
            "financial_score": round(float(f_score), 1) if f_score is not None else 0,
            "cashflow_score":  round(float(c_score), 1) if c_score is not None else 0,
            "risk_score":      round(float(r_score), 1) if r_score is not None else 0,
        },
    }
