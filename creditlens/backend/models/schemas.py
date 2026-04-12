"""
CreditLens Pydantic schemas (v2 — unified JSON response)
"""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ProfileInput(BaseModel):
    company_name: str = Field(..., min_length=1, description="Name of the company")
    loan_amount: float = Field(..., gt=0, description="Requested loan amount in INR")


class AnalysisRequest(ProfileInput):
    file_id: Optional[str] = Field(None, description="Uploaded file ID from /api/upload")


class AgentOutput(BaseModel):
    score: float = Field(..., ge=0, le=100)
    signals: List[str] = Field(default_factory=list)
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ChartData(BaseModel):
    labels: List[str]
    inflow: List[float]
    outflow: List[float]


# ── New unified response structure ────────────────────────────

class RiskFlag(BaseModel):
    text: str
    severity: str = "medium"  # "low" | "medium" | "high"


class ScoresBlock(BaseModel):
    credit_score: int = Field(..., ge=0, le=100)
    trust_score: int = Field(..., ge=0, le=100)
    risk_level: str = Field(..., description="Low | Moderate | High")


class SummaryBlock(BaseModel):
    headline: str
    decision: str


class InsightItem(BaseModel):
    score: int
    label: str


class InsightsBlock(BaseModel):
    financial_health: InsightItem
    cashflow_stability: InsightItem
    risk_profile: InsightItem


class VisualDataBlock(BaseModel):
    cashflow_trend: Optional[ChartData] = None


class LLMAnalysisBlock(BaseModel):
    summary: str
    key_insights: List[str]
    risk_flags: List[str]
    trend: str
    confidence: str


class OrchestratorBlock(BaseModel):
    agents_used: List[str]
    processing_time: str
    data_sources: List[str]
    confidence: str


class AnalysisResponse(BaseModel):
    scores: ScoresBlock
    summary: SummaryBlock
    risk_flags: List[RiskFlag]
    insights: InsightsBlock
    visual_data: VisualDataBlock
    llm_analysis: Optional[LLMAnalysisBlock] = None
    explanation: str
    orchestrator: OrchestratorBlock


class UploadResponse(BaseModel):
    file_id: str
    filename: str
    file_type: str  # "csv" | "pdf" | "unknown"
    size_bytes: int
