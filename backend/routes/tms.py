"""Read-only TMS API proxy endpoints for Phase 3.

Supports an explicit, opt-in local sample mode (`TMS_SAMPLE_MODE=true`) for
development when the live TMS sandbox or API key is unavailable. Sample mode
never fakes live TMS authentication and always labels responses with
`is_sample_data: true` and `data_source: "local_sample"`.
"""

import re
from typing import Literal

from fastapi import APIRouter, HTTPException, Path, Query

from config import settings
from tms_client import TMSClientError, tms_client
from utils.privacy import mask_pii
from utils.sample_tms_data import (
    SAMPLE_NOTICE,
    sample_get_ndr,
    sample_get_pincode,
    sample_list_ndr,
)

router = APIRouter(prefix="/api", tags=["TMS (Read-Only)"])

_AWB_PATTERN = re.compile(r"^[A-Za-z0-9\-_]{3,64}$")
_PINCODE_PATTERN = re.compile(r"^\d{6}$")


def _validate_awb(awb: str) -> str:
    cleaned = awb.strip()
    if not _AWB_PATTERN.match(cleaned):
        raise HTTPException(status_code=400, detail="Invalid AWB format.")
    return cleaned


def _handle_tms_error(exc: TMSClientError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.message)


@router.get("/tms/status")
async def tms_status():
    """Verify whether TMS configuration and authentication are working."""
    if settings.TMS_SAMPLE_MODE:
        return {
            "configured": settings.is_tms_configured(),
            "connected": False,
            "sample_mode": True,
            "data_source": "local_sample",
            "base_url": settings.TMS_BASE_URL,
            "message": SAMPLE_NOTICE,
        }
    result = await tms_client.check_connectivity()
    return {"sample_mode": False, "data_source": "live_tms", **result}


@router.get("/ndr")
async def get_ndr_list(
    status: Literal["open", "closed", "all"] = Query("open", description="Filter NDR status"),
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    per_page: int = Query(50, ge=1, le=100, description="Records per page"),
    all_pages: bool = Query(False, description="Follow next_page (capped at max_pages)"),
    max_pages: int = Query(5, ge=1, le=20, description="Safety cap when all_pages=true"),
    awb: str | None = Query(None, description="Optional AWB filter applied to returned page"),
    mask: bool = Query(True, description="Mask customer PII in response"),
):
    """Fetch NDR records from the Dellivery TMS sandbox (or clearly labelled sample data)."""
    if settings.TMS_SAMPLE_MODE:
        if status == "all":
            result = {
                "is_sample_data": True,
                "data_source": "local_sample",
                "notice": SAMPLE_NOTICE,
                "open": sample_list_ndr("open", page=page, per_page=per_page),
                "closed": sample_list_ndr("closed", page=page, per_page=per_page),
            }
        else:
            result = sample_list_ndr(status=status, page=page, per_page=per_page)

        if awb and isinstance(result, dict):
            target = awb.strip().upper()
            if isinstance(result.get("items"), list):
                result["items"] = [
                    item
                    for item in result["items"]
                    if target in str(item.get("awb") or "").upper()
                ]
        return mask_pii(result) if mask else result

    try:
        if status == "all":
            open_data = await tms_client.list_ndr(status="open", page=page, per_page=per_page)
            closed_data = await tms_client.list_ndr(status="closed", page=page, per_page=per_page)
            result = {"open": open_data, "closed": closed_data}
        elif all_pages:
            result = await tms_client.list_ndr_all_pages(
                status=status,
                per_page=per_page,
                max_pages=max_pages,
            )
        else:
            result = await tms_client.list_ndr(status=status, page=page, per_page=per_page)

        if awb and isinstance(result, dict):
            target = awb.strip().upper()
            for key in ("items", "data", "results", "ndr_events"):
                if isinstance(result.get(key), list):
                    result[key] = [
                        item
                        for item in result[key]
                        if isinstance(item, dict)
                        and target in str(item.get("awb") or item.get("tracking_number") or "").upper()
                    ]

        return mask_pii(result) if mask else result
    except TMSClientError as exc:
        raise _handle_tms_error(exc) from exc


@router.get("/ndr/{awb}")
async def get_ndr_detail(
    awb: str = Path(..., description="Shipment AWB number"),
    mask: bool = Query(True, description="Mask customer PII in response"),
):
    """Fetch a specific NDR record by AWB."""
    cleaned_awb = _validate_awb(awb)
    if settings.TMS_SAMPLE_MODE:
        record = sample_get_ndr(cleaned_awb)
        if record is None:
            raise HTTPException(
                status_code=404,
                detail=f"Sample NDR record for AWB '{cleaned_awb}' not found.",
            )
        return mask_pii(record) if mask else record

    try:
        result = await tms_client.get_ndr_by_awb(cleaned_awb)
        return mask_pii(result) if mask else result
    except TMSClientError as exc:
        raise _handle_tms_error(exc) from exc


@router.get("/pincodes/{pincode}")
async def check_pincode(
    pincode: str = Path(..., description="6-digit Indian pincode"),
):
    """Check pincode serviceability from the Dellivery TMS sandbox (or clearly labelled sample data)."""
    cleaned = pincode.strip()
    if not _PINCODE_PATTERN.match(cleaned):
        raise HTTPException(status_code=400, detail="Pincode must be a 6-digit number.")
    if settings.TMS_SAMPLE_MODE:
        return sample_get_pincode(cleaned)

    try:
        return await tms_client.get_pincode(cleaned)
    except TMSClientError as exc:
        raise _handle_tms_error(exc) from exc
