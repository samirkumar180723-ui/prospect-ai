"""CSV import/export — the Google Sheets & HubSpot bridge."""
from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import ImportResult
from app.services import sheets

router = APIRouter(prefix="/api", tags=["import-export"])


def _decode_upload(file: UploadFile) -> str:
    raw = file.file.read()
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise HTTPException(status_code=400, detail="Could not decode CSV as UTF-8.")


@router.post(
    "/import/companies",
    response_model=ImportResult,
    description="Upload a CSV (same columns as the import template). New rows are created, existing names are updated.",
)
async def import_companies(
    file: UploadFile | None = File(default=None),
    db: Session = Depends(get_db),
):
    if file is None or not file.filename:
        raise HTTPException(status_code=400, detail="Attach a CSV file in the 'file' field.")
    text = _decode_upload(file)
    created, updated, skipped = sheets.import_companies_csv(db, text)
    return ImportResult(created=created, updated=updated, skipped=skipped)


@router.get("/import/template", response_class=PlainTextResponse)
def import_template():
    """Download the CSV template (open it in Google Sheets and fill in rows)."""
    return PlainTextResponse(
        sheets.import_template_csv(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=companies_import_template.csv"},
    )


@router.get("/export/companies", response_class=PlainTextResponse)
def export_companies(db: Session = Depends(get_db)):
    """Full pipeline snapshot: import columns + status, fit, outreach, next follow-up."""
    return PlainTextResponse(
        "\ufeff" + sheets.export_companies_csv(db),  # BOM: opens cleanly in Excel
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=prospectai_leads.csv"},
    )


@router.get("/export/hubspot", response_class=PlainTextResponse)
def export_hubspot(db: Session = Depends(get_db)):
    """Companies in HubSpot's company-import column format (Settings > Import)."""
    return PlainTextResponse(
        "\ufeff" + sheets.export_hubspot_csv(db),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=hubspot_companies_import.csv"},
    )
