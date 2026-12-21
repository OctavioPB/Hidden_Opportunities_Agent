"""
Contract intake and review.

The API has no authentication, so uploads are accepted only in DEMO_MODE:
use synthetic contracts until access control exists.
"""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import config
from src.contracts import ocr, store

router = APIRouter(tags=["contracts"])


class ConfirmRequest(BaseModel):
    consent: Literal["granted", "denied", "unknown"]
    effective_date: date | None = None
    renewal_date: date | None = None
    term_months: int | None = Field(None, ge=1, le=600)
    notice_days: int | None = Field(None, ge=0, le=730)
    auto_renews: bool | None = None
    confirmed_by: str


@router.get("/contracts/status")
def status() -> dict:
    reason = ocr.unavailable_reason()
    if not config.DEMO_MODE:
        reason = "Contract upload is disabled outside DEMO_MODE until the API has authentication."
    return {
        "available": reason is None,
        "reason": reason,
        "require_consent": config.REQUIRE_CONTRACT_CONSENT,
        "max_mb": config.MAX_CONTRACT_MB,
    }


@router.get("/contracts/renewals")
def renewals(days: int = Query(90, ge=1, le=730)) -> list[dict]:
    return store.upcoming_renewals(days)


@router.get("/contracts")
def list_all(client_id: str | None = None) -> list[dict]:
    return store.list_contracts(client_id)


@router.post("/contracts")
def upload(client_id: Annotated[str, Form()], file: Annotated[UploadFile, File()]) -> dict:
    if not config.DEMO_MODE:
        raise HTTPException(403, "Contract upload is disabled outside DEMO_MODE.")
    # Read one byte past the limit so oversize files are refused without loading them whole
    content = file.file.read(config.MAX_CONTRACT_MB * 1024 * 1024 + 1)
    try:
        return store.create_contract(client_id, file.filename or "contract.pdf", content)
    except ocr.OcrError as exc:
        raise HTTPException(503 if ocr.unavailable_reason() else 422, str(exc)) from exc


@router.get("/contracts/{contract_id}")
def detail(contract_id: str) -> dict:
    return store.get_contract(contract_id)


@router.get("/contracts/{contract_id}/file")
def original(contract_id: str) -> FileResponse:
    return FileResponse(
        store.contract_file(contract_id),
        media_type="application/pdf",
        headers={"Content-Disposition": "inline", "X-Content-Type-Options": "nosniff"},
    )


@router.put("/contracts/{contract_id}/confirm")
def confirm(contract_id: str, req: ConfirmRequest) -> dict:
    values = req.model_dump(mode="json", exclude={"confirmed_by"})
    return store.confirm_contract(contract_id, values, req.confirmed_by)


@router.post("/contracts/{contract_id}/reject")
def reject(contract_id: str) -> dict:
    return store.reject_contract(contract_id)
