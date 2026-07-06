from __future__ import annotations

import os
import uuid

from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.orm import Session

from db.session import get_db
from db.models import Report
from services.ingestion import ingest_report
from config import settings

router = APIRouter()


@router.post("/upload")
def upload_report(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """
    Upload a Wiz vulnerability report (CSV or XLS/XLSX).
    Parses the file, maps assets to repos, and persists to DB.
    """
    allowed = {".csv", ".xls", ".xlsx"}
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in allowed:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext}'. Allowed: {', '.join(allowed)}",
        )

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    saved_name = f"{uuid.uuid4().hex}{ext}"
    save_path = os.path.join(settings.UPLOAD_DIR, saved_name)

    try:
        contents = file.file.read()
        with open(save_path, "wb") as f:
            f.write(contents)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to save file: {exc}")

    try:
        report = ingest_report(save_path, file.filename or saved_name, db)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=f"Failed to parse report: {exc}")

    return {
        "id": report.id,
        "original_filename": report.original_filename,
        "row_count": report.row_count,
        "mapped_count": report.mapped_count,
        "status": report.status,
        "uploaded_at": report.uploaded_at.isoformat(),
    }


@router.get("/reports")
def list_reports(db: Session = Depends(get_db)):
    """List all uploaded reports."""
    reports = db.query(Report).order_by(Report.uploaded_at.desc()).all()
    return [
        {
            "id": r.id,
            "original_filename": r.original_filename,
            "row_count": r.row_count,
            "mapped_count": r.mapped_count,
            "status": r.status,
            "uploaded_at": r.uploaded_at.isoformat(),
        }
        for r in reports
    ]
