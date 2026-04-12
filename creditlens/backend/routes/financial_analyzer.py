"""
Financial Records Analyzer route — dedicated endpoint for the AI Financial Records Analyzer tool.
Accepts a file_id (CSV only), runs LLM-powered analysis via Gemini, and returns structured insights.
Does NOT call Polygon.io — this tool is purely file-driven.
"""
import tempfile
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from services.llm_financial_analyzer import analyze_financial_records
from services.financial_agent import financial_agent
from services.cashflow_agent import cashflow_agent

router = APIRouter()

UPLOAD_DIR = Path(tempfile.gettempdir()) / "creditlens_uploads"


class FinancialAnalysisRequest(BaseModel):
    file_id: str


@router.post("/analyze-financial")
async def analyze_financial(request: FinancialAnalysisRequest):
    """
    Dedicated endpoint for the AI Financial Records Analyzer tool.
    Locates the uploaded CSV by file_id, runs LLM analysis, and returns insights.
    """
    # Resolve the uploaded file — CSV only for this tool
    file_path: Optional[Path] = None
    candidate = UPLOAD_DIR / f"{request.file_id}.csv"
    if candidate.exists():
        file_path = candidate
    else:
        raise HTTPException(
            status_code=400,
            detail="Uploaded CSV file could not be found on the server. Please re-upload."
        )

    # Run the LLM financial analysis
    try:
        llm_result = analyze_financial_records(file_path, "csv")
    except ValueError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Financial analysis failed: {str(exc)}"
        )

    if llm_result is None:
        raise HTTPException(
            status_code=422,
            detail=(
                "Could not analyze this CSV. Please ensure it has a date column "
                "(date/transaction_date/value_date) and an amount column (amount/net_amount/value)."
            )
        )

    # Also run the financial and cashflow agents for supplementary metadata
    try:
        fin_result = financial_agent(file_path, "csv", {})
        cashflow_result = cashflow_agent(file_path, "csv")
    except Exception:
        fin_result = {"score": None, "signals": [], "metadata": {}}
        cashflow_result = {"score": None, "signals": [], "metadata": {}}

    return {
        "llm_analysis": llm_result,
        "financial_signals": fin_result.get("signals", []),
        "cashflow_signals": cashflow_result.get("signals", []),
        "metadata": {
            **fin_result.get("metadata", {}),
            **cashflow_result.get("metadata", {}),
        }
    }
