"""Database-backed API endpoints for shipments, full NDR/conversation graph, and timelines."""

import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from config import settings
from database import check_db_connectivity, get_db, get_session_factory
from models import (
    AgentAction,
    Conversation,
    Customer,
    NDREvent,
    Shipment,
    ShipmentTimeline,
)
from schemas.database import (
    AgentActionOut,
    ConversationDetailOut,
    ConversationOut,
    MessageOut,
    NDREventOut,
    ShipmentOut,
    TimelineEventOut,
)
from services.repository import (
    get_conversation_detail,
    get_shipment_by_awb,
    get_shipment_timeline,
    list_conversations,
    seed_sample_records,
)
from tms_client import TMSClientError, tms_client
from utils.privacy import mask_email, mask_pii, mask_phone
from utils.sample_tms_data import SAMPLE_NOTICE, sample_get_shipment

router = APIRouter(prefix="/api", tags=["Database"])

_AWB_PATTERN = re.compile(r"^[A-Za-z0-9\-_]{3,64}$")


def _validate_awb(awb: str) -> str:
    cleaned = awb.strip()
    if not _AWB_PATTERN.match(cleaned):
        raise HTTPException(status_code=400, detail="Invalid AWB format.")
    return cleaned


def _serialize_shipment(shipment: Shipment, *, mask: bool) -> dict:
    data = ShipmentOut.model_validate(shipment).model_dump(mode="json")
    if mask:
        data["customer_phone"] = mask_phone(data["customer_phone"])
        if data.get("customer_email"):
            data["customer_email"] = mask_email(data["customer_email"])
    return data


@router.get("/db/status")
async def database_status():
    """Report PostgreSQL connectivity without exposing DATABASE_URL."""
    return await check_db_connectivity()


@router.get("/shipments")
async def get_shipments(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    per_page: int = Query(20, ge=1, le=100, description="Records per page"),
    status: str | None = Query(None, description="Filter by shipment_status"),
    view: str | None = Query(
        None,
        description="Quick view filter: all, delivered, failed, open_ndr, reattempt_scheduled, address_updated, rto, rescued, unresolved",
    ),
    payment_mode: str | None = Query(None, description="Filter by COD or PREPAID"),
    ndr_reason: str | None = Query(None, description="Filter by NDR failure reason substring"),
    pincode: str | None = Query(None, description="Filter by 6-digit pincode"),
    data_source: Literal["live_tms", "local_sample", "imported_dataset"] | None = Query(
        None,
        description="Filter by source",
    ),
    search: str | None = Query(None, description="Search by AWB or customer name"),
    mask: bool = Query(True, description="Mask customer PII in response"),
    session: AsyncSession = Depends(get_db),
):
    """List shipments from PostgreSQL enriched with NDR status, reason, and linked conversation ID."""
    try:
        stmt = (
            select(Shipment)
            .options(
                selectinload(Shipment.ndr_events),
                selectinload(Shipment.conversations),
            )
        )
        if status:
            stmt = stmt.where(Shipment.shipment_status == status)
        if payment_mode:
            stmt = stmt.where(func.upper(Shipment.payment_mode) == payment_mode.strip().upper())
        if pincode:
            stmt = stmt.where(Shipment.pincode == pincode.strip())
        if data_source:
            stmt = stmt.where(Shipment.data_source == data_source)
        if search:
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(Shipment.awb.ilike(pattern), Shipment.customer_name.ilike(pattern))
            )

        stmt = stmt.order_by(Shipment.created_at.desc(), Shipment.id.desc())
        all_shipments = list((await session.execute(stmt)).scalars().all())

        # Enrich and apply view / ndr_reason filters cleanly without inventing data
        enriched: list[dict] = []
        reason_filter = ndr_reason.strip().lower() if ndr_reason else ""
        view_key = (view or "").strip().lower()

        for shp in all_shipments:
            ndr_sorted = sorted(shp.ndr_events, key=lambda e: (e.created_at, e.id))
            conv_sorted = sorted(shp.conversations, key=lambda c: (c.started_at, c.id))
            latest_ndr = ndr_sorted[-1] if ndr_sorted else None
            latest_conv = conv_sorted[-1] if conv_sorted else None

            ndr_reason_val = latest_ndr.reason_description if latest_ndr else None
            ndr_status_val = latest_ndr.event_status if latest_ndr else None
            resolution_val = latest_conv.resolution_type if latest_conv else None
            conv_status_val = latest_conv.conversation_status if latest_conv else None

            if reason_filter and (not ndr_reason_val or reason_filter not in ndr_reason_val.lower()):
                continue

            if view_key and view_key != "all":
                if view_key == "delivered" and shp.shipment_status != "delivered":
                    continue
                elif view_key == "failed" and shp.shipment_status not in ("ndr", "failed"):
                    continue
                elif view_key == "open_ndr" and ndr_status_val != "open":
                    continue
                elif view_key == "reattempt_scheduled" and shp.shipment_status != "reattempt_scheduled":
                    continue
                elif view_key == "address_updated" and resolution_val != "update_address":
                    continue
                elif view_key == "rto" and shp.shipment_status not in ("rto_confirmed", "rto"):
                    continue
                elif view_key == "rescued" and shp.shipment_status not in ("reattempt_scheduled", "delivered", "rescued"):
                    continue
                elif view_key == "unresolved" and conv_status_val in ("resolved", "closed"):
                    continue

            row = _serialize_shipment(shp, mask=mask)
            row.update(
                {
                    "attempt_count": len(ndr_sorted),
                    "ndr_status": ndr_status_val,
                    "ndr_reason": ndr_reason_val,
                    "last_attempt_at": latest_ndr.created_at.isoformat() if latest_ndr else None,
                    "resolution_status": resolution_val or conv_status_val or "none",
                    "conversation_id": latest_conv.id if latest_conv else None,
                    "conversation_count": len(conv_sorted),
                    "language": latest_conv.detected_language if latest_conv else (latest_ndr.language if latest_ndr else None),
                }
            )
            enriched.append(row)

        total = len(enriched)
        start = (page - 1) * per_page
        page_items = enriched[start : start + per_page]

        return {
            "page": page,
            "per_page": per_page,
            "total": total,
            "items": page_items,
        }
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Database error while fetching shipments ({type(exc).__name__}).",
        ) from exc


@router.get("/shipments/{awb}/full")
async def get_shipment_full(
    awb: str = Path(..., description="Shipment AWB number"),
    mask: bool = Query(True, description="Mask customer PII in response"),
    session: AsyncSession = Depends(get_db),
):
    """Return the complete linked PostgreSQL record for a shipment by AWB.

    Relationship: Shipment -> Customer -> NDR Events -> Conversations -> Messages -> Agent Actions -> Timeline.
    """
    cleaned_awb = _validate_awb(awb)
    try:
        stmt = (
            select(Shipment)
            .options(
                selectinload(Shipment.customer),
                selectinload(Shipment.ndr_events),
                selectinload(Shipment.timeline_events),
                selectinload(Shipment.conversations).selectinload(Conversation.messages),
                selectinload(Shipment.conversations).selectinload(Conversation.agent_actions),
            )
            .where(Shipment.awb == cleaned_awb)
        )
        shp = (await session.execute(stmt)).scalar_one_or_none()
        if shp is None:
            raise HTTPException(
                status_code=404,
                detail=f"Shipment '{cleaned_awb}' not found in database.",
            )

        customer_data = None
        if shp.customer is not None:
            c = shp.customer
            customer_data = {
                "id": c.id,
                "customer_name": c.customer_name,
                "phone": mask_phone(c.phone) if mask else c.phone,
                "email": (mask_email(c.email) if (mask and c.email) else c.email),
                "preferred_language": c.preferred_language,
                "opt_out": c.opt_out,
                "data_source": c.data_source,
            }

        ndr_events = [
            NDREventOut.model_validate(e).model_dump(mode="json")
            for e in sorted(shp.ndr_events, key=lambda x: (x.created_at, x.id))
        ]
        timeline_events = [
            TimelineEventOut.model_validate(e).model_dump(mode="json")
            for e in sorted(shp.timeline_events, key=lambda x: (x.created_at, x.id))
        ]

        conversations = []
        for conv in sorted(shp.conversations, key=lambda x: (x.started_at, x.id)):
            c_dict = ConversationOut.model_validate(conv).model_dump(mode="json")
            c_dict["messages"] = [
                MessageOut.model_validate(m).model_dump(mode="json")
                for m in sorted(conv.messages, key=lambda x: (x.created_at, x.id))
            ]
            c_dict["agent_actions"] = [
                AgentActionOut.model_validate(a).model_dump(mode="json")
                for a in sorted(conv.agent_actions, key=lambda x: (x.created_at, x.id))
            ]
            conversations.append(c_dict)

        return {
            "data_source": shp.data_source,
            "is_sample_data": shp.data_source == "local_sample",
            "shipment": _serialize_shipment(shp, mask=mask),
            "customer": customer_data,
            "ndr_events": ndr_events,
            "conversations": conversations,
            "timeline_events": timeline_events,
        }
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Database error while loading shipment details ({type(exc).__name__}).",
        ) from exc


@router.get("/shipments/{awb}")
async def get_shipment_detail(
    awb: str = Path(..., description="Shipment AWB number"),
    source: Literal["auto", "db", "tms"] = Query(
        "auto",
        description="auto: DB first then TMS/sample; db: PostgreSQL only; tms: TMS/sample only",
    ),
    mask: bool = Query(True, description="Mask customer PII in response"),
):
    """Fetch a shipment by AWB from PostgreSQL or the TMS client."""
    cleaned_awb = _validate_awb(awb)

    if source in ("auto", "db"):
        factory = get_session_factory()
        if factory is None:
            if source == "db":
                raise HTTPException(
                    status_code=503,
                    detail="DATABASE_URL is not configured in backend/.env.",
                )
        else:
            try:
                async with factory() as session:
                    shipment = await get_shipment_by_awb(session, cleaned_awb)
                    if shipment is not None:
                        return {
                            "data_source": shipment.data_source,
                            "is_sample_data": shipment.data_source == "local_sample",
                            "shipment": _serialize_shipment(shipment, mask=mask),
                        }
                    if source == "db":
                        raise HTTPException(
                            status_code=404,
                            detail=f"Shipment '{cleaned_awb}' not found in database.",
                        )
            except HTTPException:
                raise
            except SQLAlchemyError as exc:
                if source == "db":
                    raise HTTPException(
                        status_code=500,
                        detail=f"Database error while fetching shipment ({type(exc).__name__}).",
                    ) from exc

    if settings.TMS_SAMPLE_MODE:
        record = sample_get_shipment(cleaned_awb)
        if record is None:
            raise HTTPException(
                status_code=404,
                detail=f"Sample shipment '{cleaned_awb}' not found.",
            )
        return mask_pii(record) if mask else record

    try:
        result = await tms_client.get_shipment(cleaned_awb)
        return mask_pii(result) if mask else result
    except TMSClientError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc


@router.get("/shipments/{awb}/timeline")
async def get_timeline(
    awb: str = Path(..., description="Shipment AWB number"),
    session: AsyncSession = Depends(get_db),
):
    """Retrieve the chronological timeline for a shipment stored in PostgreSQL."""
    cleaned_awb = _validate_awb(awb)
    try:
        shipment, events = await get_shipment_timeline(session, cleaned_awb)
        if shipment is None:
            raise HTTPException(
                status_code=404,
                detail=f"Shipment '{cleaned_awb}' not found in database.",
            )
        return {
            "awb": shipment.awb,
            "data_source": shipment.data_source,
            "events": [TimelineEventOut.model_validate(e).model_dump(mode="json") for e in events],
        }
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Database error while fetching timeline ({type(exc).__name__}).",
        ) from exc


@router.get("/conversations")
async def get_conversations(
    page: int = Query(1, ge=1, description="Page number (1-indexed)"),
    per_page: int = Query(20, ge=1, le=100, description="Records per page"),
    status: str | None = Query(None, description="Filter by conversation_status"),
    awb: str | None = Query(None, description="Filter by shipment AWB"),
    session: AsyncSession = Depends(get_db),
):
    """List customer conversations stored in PostgreSQL (with linked AWB)."""
    try:
        items, total = await list_conversations(
            session,
            page=page,
            per_page=per_page,
            status=status,
            awb=awb,
        )
        # Attach AWB lookup for clean UI display
        shipment_ids = list({c.shipment_id for c in items})
        awb_map: dict[int, str] = {}
        if shipment_ids:
            rows = (
                await session.execute(
                    select(Shipment.id, Shipment.awb).where(Shipment.id.in_(shipment_ids))
                )
            ).all()
            awb_map = {sid: awb_val for sid, awb_val in rows}

        out_items = []
        for c in items:
            d = ConversationOut.model_validate(c).model_dump(mode="json")
            d["awb"] = awb_map.get(c.shipment_id)
            out_items.append(d)

        return {
            "page": page,
            "per_page": per_page,
            "total": total,
            "items": out_items,
        }
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Database error while fetching conversations ({type(exc).__name__}).",
        ) from exc


@router.get("/conversations/{conversation_id}")
async def get_conversation(
    conversation_id: int = Path(..., ge=1, description="Conversation ID"),
    session: AsyncSession = Depends(get_db),
):
    """Fetch a single conversation including its messages, agent actions, and linked AWB."""
    try:
        conv = await get_conversation_detail(session, conversation_id)
        if conv is None:
            raise HTTPException(
                status_code=404,
                detail=f"Conversation {conversation_id} not found.",
            )
        shp = (
            await session.execute(select(Shipment.awb).where(Shipment.id == conv.shipment_id))
        ).scalar_one_or_none()
        payload = ConversationDetailOut.model_validate(conv).model_dump(mode="json")
        payload["awb"] = shp
        return payload
    except HTTPException:
        raise
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Database error while fetching conversation ({type(exc).__name__}).",
        ) from exc


@router.post("/sample/seed")
async def seed_sample_data(session: AsyncSession = Depends(get_db)):
    """Insert clearly labelled sample NDR records into PostgreSQL.

    Strictly disabled unless TMS_SAMPLE_MODE=true in backend/.env.
    """
    if not settings.TMS_SAMPLE_MODE:
        raise HTTPException(
            status_code=403,
            detail="Sample seeding is disabled. Set TMS_SAMPLE_MODE=true in backend/.env to allow local sample data.",
        )
    try:
        summary = await seed_sample_records(session)
        return {
            "is_sample_data": True,
            "data_source": "local_sample",
            "notice": SAMPLE_NOTICE,
            **summary,
        }
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Database error while seeding sample records ({type(exc).__name__}).",
        ) from exc
