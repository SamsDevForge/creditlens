"""
Fraud & Anomaly Detection route — POST /api/fraud-detect
Accepts an uploaded CSV file_id and runs the full fraud detection pipeline.
No mock data. Fails clearly if no real file is provided.
"""
import tempfile
from pathlib import Path
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional

from services.fraud_detection_service import run_fraud_detection

router = APIRouter()

UPLOAD_DIR = Path(tempfile.gettempdir()) / "creditlens_uploads"


class FraudDetectRequest(BaseModel):
    file_id: str = Field(..., min_length=1, description="Uploaded CSV file ID from /api/upload")


@router.post("/fraud-detect")
async def fraud_detect(request: FraudDetectRequest):
    """
    Run multi-method fraud & anomaly detection on an uploaded transaction CSV.

    Data flow:
    1. Resolve uploaded file from temp directory
    2. Parse real transaction data (no mock fallback)
    3. Apply Z-Score, IQR, Isolation Forest, velocity, round-number, duplicate, reversal detection
    4. Return structured anomaly JSON with risk score

    Fails with HTTP 400/422 if no file or insufficient data.
    """
    # Resolve file
    csv_path = UPLOAD_DIR / f"{request.file_id}.csv"
    if not csv_path.exists():
        raise HTTPException(
            status_code=404,
            detail=(
                "Uploaded CSV file not found on the server. "
                "Please upload a valid transaction CSV file first."
            ),
        )

    try:
        result = run_fraud_detection(csv_path)
        return result
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Internal analysis error: {exc}",
        )
