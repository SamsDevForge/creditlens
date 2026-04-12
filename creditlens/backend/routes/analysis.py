"""
Analysis route — orchestrates the full multi-agent pipeline.
All data MUST come from uploaded files or external API. Zero mock fallbacks.
Returns unified JSON: scores, summary, risk_flags, insights, visual_data, explanation, orchestrator
"""
import time
import tempfile
from pathlib import Path
from fastapi import APIRouter, HTTPException

from models.schemas import (
    AnalysisRequest, AnalysisResponse,
    ScoresBlock, SummaryBlock, RiskFlag, InsightsBlock, InsightItem,
    VisualDataBlock, ChartData, OrchestratorBlock,
)
from services.profile_agent import profile_agent
from services.financial_agent import financial_agent
from services.cashflow_agent import cashflow_agent
from services.risk_agent import risk_agent
from services.scoring_agent import scoring_agent
from services.explanation_agent import explanation_agent
from services.external_api import fetch_company_data
from services.llm_financial_analyzer import analyze_financial_records

router = APIRouter()

UPLOAD_DIR = Path(tempfile.gettempdir()) / "creditlens_uploads"


@router.post("/analyze", response_model=AnalysisResponse)
async def analyze(request: AnalysisRequest):
    """Run the full multi-agent credit analysis pipeline."""
    t0 = time.time()

    data_sources = []

    # ── Validate: at least one real input must exist ───────────
    if not request.file_id and not request.company_name:
        raise HTTPException(
            status_code=400,
            detail="Please upload a file or enter valid company details"
        )

    # ── Fetch External Data (Polygon.io) ───────────────────────
    ext_data: dict = {}
    external_api_error: str = ""
    try:
        ext_data = await fetch_company_data(request.company_name)
        data_sources.append("external_api")
    except ValueError as exc:
        external_api_error = str(exc)
        # Only block if no file was uploaded either
        if not request.file_id:
            raise HTTPException(status_code=400, detail=str(exc))

    # ── Resolve uploaded file ─────────────────────────────────
    file_path = None
    file_type = None

    if request.file_id:
        for ext in ("csv", "pdf"):
            candidate = UPLOAD_DIR / f"{request.file_id}.{ext}"
            if candidate.exists():
                file_path = candidate
                file_type = ext
                data_sources.append(f"uploaded_{ext}")
                break

        if not file_path and not ext_data:
            raise HTTPException(
                status_code=400,
                detail="Uploaded file could not be found on the server. Please re-upload."
            )

    # ── Enforce: must have at least one real data source ───────
    if not data_sources:
        raise HTTPException(
            status_code=400,
            detail="Please upload a file or enter valid company details"
        )

    # ── Build profile from REAL data only ─────────────────────
    # years_in_operation and industry are taken strictly from Polygon.io.
    # If API failed and only a file is available, they remain None/unknown.
    years_in_operation = ext_data.get("years_in_operation") if ext_data else None
    industry = ext_data.get("industry") if ext_data else None

    profile_data = {
        "company_name": request.company_name,
        "industry": industry or "Unknown",
        "years_in_operation": years_in_operation if years_in_operation is not None else 0,
        "loan_amount": request.loan_amount,
        # Real financials from API (used by financial_agent for no-file path)
        "revenue": ext_data.get("revenue", 0),
        "expenses": ext_data.get("expenses", 0),
    }

    # ── Agent Pipeline ────────────────────────────────────────
    profile_result   = profile_agent(profile_data)
    financial_result = financial_agent(file_path, file_type, profile_data)
    cashflow_result  = cashflow_agent(file_path, file_type)
    risk_result      = risk_agent(file_path, file_type, financial_result, cashflow_result)
    scoring_result   = scoring_agent(profile_result, financial_result, cashflow_result, risk_result)
    llm_analysis_res = analyze_financial_records(file_path, file_type)
    explanation_text = explanation_agent(
        profile_result, financial_result, cashflow_result,
        risk_result, scoring_result, profile_data,
    )

    elapsed = round(time.time() - t0, 2)

    # ── Build unified response ────────────────────────────────
    credit_score = scoring_result["credit_score"]
    trust_score  = scoring_result["trust_score"]
    risk_level   = scoring_result["risk_level"]
    breakdown    = scoring_result.get("breakdown", {})

    # Scores
    scores = ScoresBlock(
        credit_score=credit_score,
        trust_score=trust_score,
        risk_level=risk_level,
    )

    # Summary
    summary = SummaryBlock(
        headline=_build_headline(credit_score, risk_level),
        decision=_build_decision(credit_score, request.loan_amount),
    )

    # Risk flags with severity
    all_signals = (
        profile_result.get("signals", [])
        + financial_result.get("signals", [])
        + cashflow_result.get("signals", [])
        + risk_result.get("signals", [])
    )
    risk_flags = [
        RiskFlag(text=s, severity=_classify_severity(s))
        for s in all_signals
    ]

    # Insights
    insights = InsightsBlock(
        financial_health=InsightItem(
            score=round(breakdown.get("financial_score", 50)),
            label=_score_label(breakdown.get("financial_score", 50)),
        ),
        cashflow_stability=InsightItem(
            score=round(breakdown.get("cashflow_score", 50)),
            label=_score_label(breakdown.get("cashflow_score", 50)),
        ),
        risk_profile=InsightItem(
            score=round(breakdown.get("risk_score", 50)),
            label=_score_label(breakdown.get("risk_score", 50)),
        ),
    )

    # Visual data
    chart = None
    raw_chart = cashflow_result.get("metadata", {}).get("chart_data")
    if raw_chart:
        chart = ChartData(
            labels=raw_chart.get("labels", []),
            inflow=raw_chart.get("inflow", []),
            outflow=raw_chart.get("outflow", []),
        )
    visual_data = VisualDataBlock(cashflow_trend=chart)

    # Orchestrator metadata
    confidence = "high" if credit_score >= 70 else ("medium" if credit_score >= 45 else "low")
    orchestrator = OrchestratorBlock(
        agents_used=["profile", "financial", "cashflow", "risk", "scoring", "explanation", "llm_financial"],
        processing_time=f"{elapsed}s",
        data_sources=data_sources,
        confidence=confidence,
    )

    return AnalysisResponse(
        scores=scores,
        summary=summary,
        risk_flags=risk_flags,
        insights=insights,
        visual_data=visual_data,
        llm_analysis=llm_analysis_res,
        explanation=explanation_text,
        orchestrator=orchestrator,
    )


# ── Helpers ───────────────────────────────────────────────────

def _build_headline(score: int, risk_level: str) -> str:
    if score >= 75:
        return "Strong Credit Profile Identified"
    if score >= 60:
        return "Moderate Credit Risk Detected"
    if score >= 45:
        return "Elevated Credit Risk — Review Required"
    return "High Credit Risk — Detailed Due Diligence Advised"


def _build_decision(score: int, loan_amount: float) -> str:
    amt = f"₹{loan_amount:,.0f}"
    if score >= 75:
        return f"The {amt} facility can be considered for approval with standard monitoring."
    if score >= 60:
        return f"Proceed with caution for {amt}. Consider enhanced covenants or collateral."
    if score >= 45:
        return f"High-risk for {amt}. Reduce exposure and require strong collateral."
    return f"Recommend declining or deferring the {amt} request pending improvements."


def _classify_severity(signal: str) -> str:
    s = signal.lower()
    if any(w in s for w in ["critical", "fraud", "severe", "cannot", "negative", "accelerating"]):
        return "high"
    if any(w in s for w in ["no major", "no significant", "acceptable", "within"]):
        return "low"
    return "medium"


def _score_label(score: float) -> str:
    if score >= 75:
        return "Strong"
    if score >= 60:
        return "Fair"
    if score >= 45:
        return "Weak"
    return "Critical"
