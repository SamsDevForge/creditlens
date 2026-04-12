"""
Benchmark route — POST /api/benchmark
Accepts company name + optional file_id.
Fetches real company data via Polygon.io and/or parses uploaded CSV,
then compares against the industry benchmark dataset.
"""
import tempfile
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from services.external_api import fetch_company_data
from services.benchmark_service import compute_benchmark

router = APIRouter()

UPLOAD_DIR = Path(tempfile.gettempdir()) / "creditlens_uploads"


class BenchmarkRequest(BaseModel):
    company_name: str = Field(..., min_length=1, description="Company to benchmark")
    file_id: Optional[str] = Field(None, description="Optional uploaded file ID")


@router.post("/benchmark")
async def benchmark(request: BenchmarkRequest):
    """
    Run industry benchmark comparison for a company.

    Data flow:
    1. Fetch real financials from Polygon.io using company_name
    2. Optionally parse uploaded CSV for cashflow trend metrics
    3. Load industry benchmarks from the JSON dataset (NOT hardcoded)
    4. Compare and return structured JSON

    Fails gracefully if no real data is available.
    """
    # ── Validate input ─────────────────────────────────────────────
    if not request.company_name.strip():
        raise HTTPException(
            status_code=400,
            detail="Please enter a valid company name to run a benchmark analysis.",
        )

    # ── Step 1: Fetch real company data from Polygon.io ───────────
    ext_data: dict = {}
    try:
        ext_data = await fetch_company_data(request.company_name)
    except ValueError as exc:
        # If no file either, we can't proceed
        if not request.file_id:
            raise HTTPException(
                status_code=400,
                detail=f"Could not retrieve company data: {exc}. "
                       "Please enter a publicly listed company name or upload a CSV with financial data.",
            )

    # ── Step 2: Parse uploaded CSV for supplemental metrics ───────
    csv_metrics: Optional[dict] = None
    if request.file_id:
        csv_path = UPLOAD_DIR / f"{request.file_id}.csv"
        if csv_path.exists():
            csv_metrics = _extract_csv_metrics(csv_path)

    # ── Step 3: Run benchmark computation ──────────────────────────
    try:
        result = compute_benchmark(
            company_name=request.company_name,
            ext_data=ext_data,
            csv_metrics=csv_metrics,
        )
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


def _extract_csv_metrics(csv_path: Path) -> Optional[dict]:
    """
    Parse the uploaded CSV to extract supplemental cashflow metrics
    (total_inflow, total_outflow, trend_pct) to enrich the benchmark.
    """
    try:
        import pandas as pd
        import numpy as np

        df = pd.read_csv(csv_path)
        df.columns = df.columns.str.strip().str.lower()

        date_col   = _detect_col(df, ["date", "transaction_date", "value_date", "txn_date"])
        amount_col = _detect_col(df, ["amount", "net_amount", "value", "transaction_amount"])
        type_col   = _detect_col(df, ["type", "transaction_type", "txn_type"])

        if not amount_col:
            return None

        df[amount_col] = pd.to_numeric(df[amount_col], errors="coerce").fillna(0)

        if type_col:
            credits = df[df[type_col].str.lower().str.contains("credit|inflow|income|revenue", na=False)][amount_col]
            debits  = df[df[type_col].str.lower().str.contains("debit|outflow|expense|payment", na=False)][amount_col]
        else:
            credits = df[df[amount_col] > 0][amount_col]
            debits  = df[df[amount_col] < 0][amount_col].abs()

        total_inflow  = float(credits.sum())
        total_outflow = float(debits.sum())

        # Trend from monthly net (if date column available)
        trend_pct = None
        if date_col:
            try:
                df[date_col] = pd.to_datetime(df[date_col], dayfirst=True, infer_datetime_format=True)
                df["month"] = df[date_col].dt.to_period("M")
                df["inflow_val"]  = df[amount_col].clip(lower=0) if not type_col else 0
                df["outflow_val"] = (-df[amount_col]).clip(lower=0) if not type_col else 0

                monthly = (
                    df.groupby("month")[amount_col].sum().reset_index().sort_values("month")
                )
                nets = monthly[amount_col].tolist()
                if len(nets) >= 4:
                    half = len(nets) // 2
                    first_avg  = float(np.mean(nets[:half]))
                    second_avg = float(np.mean(nets[half:]))
                    if first_avg != 0:
                        trend_pct = round((second_avg - first_avg) / abs(first_avg) * 100, 1)
            except Exception:
                pass

        return {
            "total_inflow":  round(total_inflow, 2),
            "total_outflow": round(total_outflow, 2),
            "trend_pct":     trend_pct,
        }

    except Exception:
        return None


def _detect_col(df, candidates: list) -> Optional[str]:
    for c in candidates:
        if c in df.columns:
            return c
    return None
