"""Validated resolution logic and TMS write-back execution (Phase 6).

Safety guarantees:
- Validates dates (rejects past dates, Sundays, >14 days ahead), pincodes (6 digits),
  and address length before attempting any TMS write.
- Checks pincode serviceability before updating an address.
- Generates deterministic Idempotency-Key headers for safe retries.
- Executes live TMS writes ONLY when valid live credentials are available.
- Never silently falls back from live TMS to sample data.
- Sample-mode simulations are explicitly labelled `data_source="local_sample"`,
  `is_sample_data=True`, and `tms_writeback_executed=False`.
"""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import logging
import re
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from config import settings
from schemas.agent import AgentDecision, SupportedLanguage
from tms_client import TMSClient, TMSClientError
from utils.sample_tms_data import sample_get_pincode

logger = logging.getLogger("dellivery-ndr-rescue.resolution")

try:
    IST = ZoneInfo("Asia/Kolkata")
except ZoneInfoNotFoundError:
    IST = timezone(timedelta(hours=5, minutes=30))

_PINCODE_RE = re.compile(r"^\d{6}$")
_SUPPORTED_SLOTS = frozenset({"morning", "afternoon", "evening"})

_MONTH_NAMES = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}
_WEEKDAY_NAMES = {
    "monday": 0, "mon": 0,
    "tuesday": 1, "tue": 1, "tues": 1,
    "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thur": 3, "thurs": 3,
    "friday": 4, "fri": 4,
    "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
}
_DMY_SLASH_RE = re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\b")
_DAY_MONTH_RE = re.compile(
    r"\b(\d{1,2})(?:st|nd|rd|th)?\s+([a-zA-Z]+)(?:,?\s+(\d{4}))?\b"
)
_MONTH_DAY_RE = re.compile(
    r"\b([a-zA-Z]+)\s+(\d{1,2})(?:st|nd|rd|th)?(?:,?\s+(\d{4}))?\b"
)

_WRITE_ACTIONS = frozenset(
    {
        "schedule_reattempt",
        "update_address",
        "change_payment_mode",
        "confirm_rto",
        "opt_out",
    }
)


@dataclass
class ResolutionResult:
    action_type: str
    status: str  # completed | simulated_local_sample | pending_confirmation | pending_writeback | validation_failed | unserviceable | failed | escalated_human | noted
    executed: bool
    tms_writeback_executed: bool
    data_source: str  # live_tms | local_sample | none
    is_sample_data: bool
    idempotency_key: str | None = None
    message: str = ""
    customer_suffix: str | None = None
    shipment_status_update: str | None = None
    payment_mode_update: str | None = None
    address_update: str | None = None
    pincode_update: str | None = None
    details: dict[str, Any] = field(default_factory=dict)


def build_idempotency_key(
    *,
    conversation_id: int,
    action_type: str,
    awb: str,
    payload: dict[str, Any],
) -> str:
    """Create a deterministic Idempotency-Key so retries safely deduplicate."""
    canonical = json.dumps(
        {
            "conversation_id": conversation_id,
            "action_type": action_type,
            "awb": awb.strip().upper(),
            "payload": payload,
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:32]
    return f"ndr-{conversation_id}-{action_type}-{digest}"


def parse_natural_date(date_str: str | None, *, today: date | None = None) -> date | None:
    """Parse ISO or natural-language dates into a `date` using Asia/Kolkata (IST)."""
    if not date_str or not date_str.strip():
        return None

    ref_today = today or datetime.now(IST).date()
    raw = date_str.strip()

    # 1. Exact ISO YYYY-MM-DD
    try:
        return date.fromisoformat(raw)
    except ValueError:
        pass

    lowered = re.sub(r"\s+", " ", raw.lower())

    # 2. Relative keywords (check "day after tomorrow" before "tomorrow")
    if "day after tomorrow" in lowered or "parso" in lowered:
        return ref_today + timedelta(days=2)
    if "tomorrow" in lowered or re.search(r"\bkal\b", lowered):
        return ref_today + timedelta(days=1)
    if "today" in lowered or re.search(r"\baaj\b", lowered):
        return ref_today

    # 3. DD/MM/YYYY or DD-MM-YYYY
    m_dmy = _DMY_SLASH_RE.search(raw)
    if m_dmy:
        day_i, month_i, year_i = int(m_dmy.group(1)), int(m_dmy.group(2)), int(m_dmy.group(3))
        if year_i < 100:
            year_i += 2000
        try:
            return date(year_i, month_i, day_i)
        except ValueError:
            pass

    # 4. "Monday, 28 December 2026" or "28 Dec 2026" or "28 Dec"
    m_dm = _DAY_MONTH_RE.search(raw)
    if m_dm:
        month_num = _MONTH_NAMES.get(m_dm.group(2).lower())
        if month_num:
            day_i = int(m_dm.group(1))
            year_i = int(m_dm.group(3)) if m_dm.group(3) else ref_today.year
            try:
                return date(year_i, month_num, day_i)
            except ValueError:
                pass

    # 5. "December 28, 2026" or "Dec 28"
    m_md = _MONTH_DAY_RE.search(raw)
    if m_md:
        month_num = _MONTH_NAMES.get(m_md.group(1).lower())
        if month_num:
            day_i = int(m_md.group(2))
            year_i = int(m_md.group(3)) if m_md.group(3) else ref_today.year
            try:
                return date(year_i, month_num, day_i)
            except ValueError:
                pass

    # 6. Weekday name alone (e.g. "Monday") -> next occurrence within 0..6 days
    for name, wd in _WEEKDAY_NAMES.items():
        if re.search(rf"\b{name}\b", lowered):
            delta = (wd - ref_today.weekday()) % 7
            if delta == 0:
                delta = 7
            return ref_today + timedelta(days=delta)

    return None


def next_valid_delivery_date(from_date: date, *, today: date | None = None) -> date | None:
    """Return the next non-Sunday date within [today, today + 3] starting after from_date."""
    ref_today = today or datetime.now(IST).date()
    max_date = ref_today + timedelta(days=3)
    candidate = max(ref_today, from_date + timedelta(days=1))
    while candidate <= max_date:
        if candidate.weekday() != 6:
            return candidate
        candidate += timedelta(days=1)
    return None


def validate_reattempt_date(date_str: str | None, *, today: date | None = None) -> tuple[str | None, str | None]:
    """Validate delivery date in IST (today through today+3, no Sundays).

    Accepts YYYY-MM-DD as well as natural-language dates like 'tomorrow',
    'day after tomorrow', 'Monday, 28 December 2026', and '28/12/2026'.
    """
    if not date_str or not date_str.strip():
        return None, "Please share a preferred delivery date (for example, Monday, 28 December 2026 or YYYY-MM-DD)."
    ref_today = today or datetime.now(IST).date()
    parsed = parse_natural_date(date_str, today=ref_today)
    if parsed is None:
        return None, "I could not understand that delivery date. Please share a date within the next 3 days (for example, 28 December 2026 or 28/12/2026)."
    if parsed < ref_today:
        return None, "Delivery date cannot be in the past. Please choose today or one of the next 3 days."
    if parsed > ref_today + timedelta(days=3):
        return None, "Delivery date must be between today and the next 3 days (IST)."
    if parsed.weekday() == 6:  # Sunday
        alt = next_valid_delivery_date(parsed, today=ref_today)
        if alt is not None:
            alt_label = alt.strftime("%A, %d %B %Y")
            return None, f"Sunday delivery is unavailable ({parsed.isoformat()}). Would {alt_label} work instead?"
        return None, "Deliveries cannot be scheduled on Sundays. Please choose Monday to Saturday."
    return parsed.isoformat(), None


def validate_time_slot(slot_str: str | None) -> tuple[str | None, str | None]:
    """Validate and normalize delivery slot to only morning, afternoon, or evening."""
    if not slot_str or not slot_str.strip():
        return None, None
    lowered = slot_str.strip().lower()
    if lowered in _SUPPORTED_SLOTS:
        return lowered, None
    if "morning" in lowered or "subah" in lowered or "காலை" in lowered:
        return "morning", None
    if "afternoon" in lowered or "dopahar" in lowered or "மதியம்" in lowered:
        return "afternoon", None
    if "evening" in lowered or "shaam" in lowered or "மாலை" in lowered:
        return "evening", None
    return None, "Unsupported delivery slot. Please choose morning, afternoon, or evening."


def normalize_time_slot(slot_str: str | None) -> str | None:
    slot, _err = validate_time_slot(slot_str)
    return slot


def validate_address_update(address: str | None, pincode: str | None) -> tuple[bool, str | None]:
    if not address or len(address.strip()) < 5:
        return False, "Please provide a more complete delivery address with landmark."
    if not pincode or not _PINCODE_RE.match(pincode.strip()):
        return False, "Please provide a valid 6-digit pincode for the updated address."
    return True, None


def _localized_status_note(key: str, language: SupportedLanguage, extra: str = "") -> str:
    notes: dict[str, dict[SupportedLanguage, str]] = {
        "live_success": {
            "english": f"Update confirmed in our delivery system. {extra}".strip(),
            "hindi": f"हमारी डिलीवरी प्रणाली में आपका अपडेट कन्फर्म हो गया है। {extra}".strip(),
            "hinglish": f"Hamare delivery system me aapka update confirm ho gaya hai. {extra}".strip(),
            "tamil": f"உங்கள் மாற்றம் எங்கள் டெலிவரி அமைப்பில் உறுதிசெய்யப்பட்டது. {extra}".strip(),
        },
        "sample_simulated": {
            "english": f"[Local Sample Mode] Action simulated locally (not sent to live TMS). {extra}".strip(),
            "hindi": f"[लोकल सैंपल मोड] यह एक्शन लोकल रूप से सिमुलेट किया गया है (लाइव TMS पर नहीं भेजा गया)। {extra}".strip(),
            "hinglish": f"[Local Sample Mode] Action locally simulate hua hai (live TMS par nahi bheja gaya). {extra}".strip(),
            "tamil": f"[உள்ளூர் மாதிரி பயன்முறை] செயல் உள்ளூரில் உருவகப்படுத்தப்பட்டது (நேரடி TMSக்கு அனுப்பப்படவில்லை). {extra}".strip(),
        },
        "live_failed": {
            "english": "I could not complete this update in our delivery system right now, so I have flagged it for our support team.",
            "hindi": "अभी डिलीवरी प्रणाली में यह अपडेट पूरा नहीं हो सका। मैंने इसे हमारी सपोर्ट टीम के लिए फ्लैग कर दिया है।",
            "hinglish": "Abhi delivery system me yeh update complete nahi ho saka. Maine isko support team ke liye flag kar diya hai.",
            "tamil": "தற்போது டெலிவரி அமைப்பில் இந்த மாற்றத்தை முடிக்க முடியவில்லை. இதை ஆதரவு குழுவுக்கு அனுப்பியுள்ளேன்.",
        },
        "pending_tms": {
            "english": "Your request is recorded and waiting for delivery system sync.",
            "hindi": "आपका अनुरोध दर्ज कर लिया गया है और डिलीवरी सिस्टम सिंक की प्रतीक्षा में है।",
            "hinglish": "Aapka request note kar liya gaya hai aur delivery system sync ke liye pending hai.",
            "tamil": "உங்கள் கோரிக்கை பதிவு செய்யப்பட்டது; டெலிவரி அமைப்பு ஒத்திசைவுக்காக காத்திருக்கிறது.",
        },
    }
    group = notes.get(key, notes["pending_tms"])
    return group.get(language, group["english"])


async def execute_resolution_action(
    *,
    conversation_id: int,
    awb: str,
    decision: AgentDecision,
    shipment_data_source: str,
    current_pincode: str,
    current_payment_mode: str,
    tms_api_key: str | None = None,
    tms_client_override: TMSClient | None = None,
    today: date | None = None,
) -> ResolutionResult:
    """Validate and execute a resolution decision against live TMS or explicit sample mode."""
    action = decision.action_type
    lang = decision.detected_language

    # Non-write actions
    if action == "escalate_human" or decision.used_fallback:
        return ResolutionResult(
            action_type=action,
            status="escalated_human",
            executed=False,
            tms_writeback_executed=False,
            data_source="none",
            is_sample_data=False,
            message="Escalated to human support.",
        )

    if action not in _WRITE_ACTIONS:
        return ResolutionResult(
            action_type=action,
            status="noted",
            executed=False,
            tms_writeback_executed=False,
            data_source="none",
            is_sample_data=False,
            message="Conversation turn noted; no TMS write action required.",
        )

    # Require explicit customer confirmation for sensitive actions (except STOP/opt_out)
    # BUT validate reattempt date/slot FIRST so Sunday or invalid dates are caught immediately
    # instead of asking the customer to confirm an invalid date!
    payload: dict[str, Any] = {}
    if action == "schedule_reattempt":
        valid_date, err = validate_reattempt_date(decision.extracted_date, today=today)
        if err or not valid_date:
            ref_today = today or datetime.now(IST).date()
            parsed_bad = parse_natural_date(decision.extracted_date, today=ref_today)
            alt_date = next_valid_delivery_date(parsed_bad, today=ref_today) if parsed_bad and parsed_bad.weekday() == 6 else None
            return ResolutionResult(
                action_type=action,
                status="validation_failed",
                executed=False,
                tms_writeback_executed=False,
                data_source="none",
                is_sample_data=False,
                message=err or "Invalid reattempt date.",
                customer_suffix=err,
                details={
                    "suggested_date": alt_date.isoformat() if alt_date else None,
                    "suggested_slot": normalize_time_slot(decision.extracted_time_slot),
                },
            )
        valid_slot, slot_err = validate_time_slot(decision.extracted_time_slot)
        if slot_err:
            return ResolutionResult(
                action_type=action,
                status="validation_failed",
                executed=False,
                tms_writeback_executed=False,
                data_source="none",
                is_sample_data=False,
                message=slot_err,
                customer_suffix=slot_err,
            )
        payload = {"date": valid_date, "slot": valid_slot}

    if action != "opt_out" and decision.needs_confirmation and not decision.confirmed_by_customer:
        return ResolutionResult(
            action_type=action,
            status="pending_confirmation",
            executed=False,
            tms_writeback_executed=False,
            data_source="none",
            is_sample_data=False,
            message="Waiting for customer confirmation before executing TMS write.",
            details={
                "pending_date": payload.get("date"),
                "pending_slot": payload.get("slot"),
            },
        )

    # 1. Validate remaining action payloads before any TMS call
    if action == "update_address":
        pincode = (decision.extracted_pincode or current_pincode or "").strip()
        ok, err = validate_address_update(decision.extracted_address, pincode)
        if not ok:
            return ResolutionResult(
                action_type=action,
                status="validation_failed",
                executed=False,
                tms_writeback_executed=False,
                data_source="none",
                is_sample_data=False,
                message=err or "Invalid address update.",
                customer_suffix=err,
            )
        payload = {"address": decision.extracted_address.strip(), "pincode": pincode}  # type: ignore[union-attr]
    elif action == "change_payment_mode":
        if current_payment_mode.upper() == "PREPAID":
            return ResolutionResult(
                action_type=action,
                status="validation_failed",
                executed=False,
                tms_writeback_executed=False,
                data_source="none",
                is_sample_data=False,
                message="Order is already PREPAID.",
                customer_suffix="Your order is already prepaid.",
            )
        payload = {"payment_mode": "PREPAID"}
    elif action == "confirm_rto":
        payload = {"reason": decision.intent or "Customer confirmed RTO/refusal"}
    elif action == "opt_out":
        payload = {"reason": "Customer requested STOP/opt-out"}

    idem_key = build_idempotency_key(
        conversation_id=conversation_id,
        action_type=action,
        awb=awb,
        payload=payload,
    )

    # 2. Explicit sample-mode simulation (only when TMS_SAMPLE_MODE=true AND shipment is local_sample)
    if settings.TMS_SAMPLE_MODE and shipment_data_source == "local_sample" and tms_client_override is None and not tms_api_key:
        if action == "update_address":
            pin_info = sample_get_pincode(payload["pincode"])
            if not pin_info.get("serviceable"):
                return ResolutionResult(
                    action_type=action,
                    status="unserviceable",
                    executed=False,
                    tms_writeback_executed=False,
                    data_source="local_sample",
                    is_sample_data=True,
                    idempotency_key=idem_key,
                    message=f"[Local Sample Mode] Pincode {payload['pincode']} is not serviceable.",
                    customer_suffix=f"Sorry, pincode {payload['pincode']} is currently not serviceable.",
                    details={"pincode_check": pin_info},
                )
        return ResolutionResult(
            action_type=action,
            status="simulated_local_sample",
            executed=True,
            tms_writeback_executed=False,
            data_source="local_sample",
            is_sample_data=True,
            idempotency_key=idem_key,
            message=f"[Local Sample Mode] Simulated {action} for {awb}.",
            customer_suffix=_localized_status_note("sample_simulated", lang),
            shipment_status_update=(
                "reattempt_scheduled" if action == "schedule_reattempt"
                else "rto_confirmed" if action == "confirm_rto"
                else None
            ),
            payment_mode_update="PREPAID" if action == "change_payment_mode" else None,
            address_update=payload.get("address") if action == "update_address" else None,
            pincode_update=payload.get("pincode") if action == "update_address" else None,
            details={"payload": payload, "simulated": True},
        )

    # 3. Live TMS execution (never silently fall back to sample data!)
    effective_key = (tms_api_key or settings.TMS_API_KEY).strip()
    if tms_client_override is None and not effective_key:
        return ResolutionResult(
            action_type=action,
            status="pending_writeback",
            executed=False,
            tms_writeback_executed=False,
            data_source="live_tms",
            is_sample_data=False,
            idempotency_key=idem_key,
            message="TMS_API_KEY is not configured; live write-back deferred.",
            customer_suffix=_localized_status_note("pending_tms", lang),
            details={"payload": payload},
        )

    owns_client = tms_client_override is None
    client = tms_client_override or TMSClient(api_key=effective_key)
    try:
        # Pincode serviceability check BEFORE updating address
        if action == "update_address":
            pin_resp = await client.get_pincode(payload["pincode"])
            if isinstance(pin_resp, dict) and pin_resp.get("serviceable") is False:
                return ResolutionResult(
                    action_type=action,
                    status="unserviceable",
                    executed=False,
                    tms_writeback_executed=False,
                    data_source="live_tms",
                    is_sample_data=False,
                    idempotency_key=idem_key,
                    message=f"Pincode {payload['pincode']} is not serviceable per TMS.",
                    customer_suffix=f"Sorry, pincode {payload['pincode']} is currently not serviceable.",
                    details={"pincode_check": pin_resp},
                )

        if action == "schedule_reattempt":
            resp = await client.schedule_reattempt(
                awb,
                date=payload["date"],
                slot=payload.get("slot"),
                idempotency_key=idem_key,
            )
            status_update = "reattempt_scheduled"
        elif action == "update_address":
            resp = await client.update_address(
                awb,
                address=payload["address"],
                pincode=payload["pincode"],
                idempotency_key=idem_key,
            )
            status_update = None
        elif action == "change_payment_mode":
            resp = await client.change_payment_mode(
                awb,
                payment_mode="PREPAID",
                idempotency_key=idem_key,
            )
            status_update = None
        elif action == "confirm_rto":
            resp = await client.confirm_rto(
                awb,
                reason=payload.get("reason"),
                idempotency_key=idem_key,
            )
            status_update = "rto_confirmed"
        else:  # opt_out
            resp = await client.opt_out(
                awb,
                reason=payload.get("reason", "Customer requested STOP/opt-out"),
                idempotency_key=idem_key,
            )
            status_update = None

        return ResolutionResult(
            action_type=action,
            status="completed",
            executed=True,
            tms_writeback_executed=True,
            data_source="live_tms",
            is_sample_data=False,
            idempotency_key=idem_key,
            message=f"TMS confirmed {action} for {awb}.",
            customer_suffix=_localized_status_note("live_success", lang),
            shipment_status_update=status_update,
            payment_mode_update="PREPAID" if action == "change_payment_mode" else None,
            address_update=payload.get("address") if action == "update_address" else None,
            pincode_update=payload.get("pincode") if action == "update_address" else None,
            details={"payload": payload, "tms_response_keys": list(resp.keys()) if isinstance(resp, dict) else []},
        )
    except TMSClientError as exc:
        logger.warning("TMS write-back failed for %s (%s): %s", awb, action, exc.message)
        return ResolutionResult(
            action_type=action,
            status="failed",
            executed=False,
            tms_writeback_executed=False,
            data_source="live_tms",
            is_sample_data=False,
            idempotency_key=idem_key,
            message=exc.message,
            customer_suffix=_localized_status_note("live_failed", lang),
            details={"payload": payload, "error_status": exc.status_code, "error_detail": exc.message},
        )
    finally:
        if owns_client:
            await client.aclose()
