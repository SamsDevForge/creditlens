"""
Upload route — accepts PDF or CSV, stores to temp dir, returns file_id
"""
import os
import uuid
import tempfile
from pathlib import Path
from fastapi import APIRouter, UploadFile, File, HTTPException

from models.schemas import UploadResponse

router = APIRouter()

# Temporary storage directory
UPLOAD_DIR = Path(tempfile.gettempdir()) / "creditlens_uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {"pdf", "csv"}
MAX_FILE_SIZE_MB = 20


@router.post("/upload", response_model=UploadResponse)
async def upload_file(file: UploadFile = File(...)):
    """
    Accept a PDF or CSV file, store it temporarily, and return a file_id.
    """
    # Validate extension
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided.")

    ext = file.filename.rsplit(".", 1)[-1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: PDF, CSV.",
        )

    # Read content
    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f} MB). Max allowed: {MAX_FILE_SIZE_MB} MB.",
        )

    # Save to temp
    file_id = str(uuid.uuid4())
    dest = UPLOAD_DIR / f"{file_id}.{ext}"
    dest.write_bytes(content)

    return UploadResponse(
        file_id=file_id,
        filename=file.filename,
        file_type=ext,
        size_bytes=len(content),
    )
