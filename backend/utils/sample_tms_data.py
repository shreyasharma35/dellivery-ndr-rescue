"""Clearly labelled sample data for local development when TMS sandbox is unavailable.

IMPORTANT:
- Only used when TMS_SAMPLE_MODE=true or explicitly invoked via `backend/seed_demo.py`.
- Every record inserted into PostgreSQL is tagged `data_source="local_sample"`.
- Never represents live TMS data or real TMS write-back success.
"""

from typing import Any

SAMPLE_NOTICE = "Sample data for local testing only — NOT from the live Dellivery TMS sandbox."

SAMPLE_SHIPMENTS: list[dict[str, Any]] = [
    {
        "awb": "SAMPLE-AWB-1001",
        "status": "ndr",
        "ndr_reason": "Customer unavailable",
        "reason_code": "CUSTOMER_UNAVAILABLE",
        "payment_mode": "COD",
        "cod_amount": 1299.0,
        "customer_name": "Aarav Verma (Sample)",
        "phone": "9876500001",
        "pincode": "122001",
        "city": "Gurugram",
        "address": "House 12, Sector 15 (Sample Address)",
        "preferred_language": "hinglish",
        "attempt_count": 1,
        "ndr_status": "open",
        "conversation_status": "open",
        "resolution_type": None,
        "messages": [
            ("agent", "Namaste Aarav, aapke order (AWB: SAMPLE-AWB-1001) ki delivery customer unavailable hone se nahi ho saki. Reattempt kab schedule karein?", "hinglish"),
            ("customer", "Kal morning me bhej dena, main ghar par rahunga.", "hinglish"),
        ],
        "action": {
            "action_type": "schedule_reattempt",
            "action_status": "pending_confirmation",
            "note": "Awaiting explicit date confirmation before simulated reattempt.",
        },
        "updated_at": "2026-12-26T10:00:00Z",
    },
    {
        "awb": "SAMPLE-AWB-1002",
        "status": "reattempt_scheduled",
        "ndr_reason": "Customer requested reattempt",
        "reason_code": "CUSTOMER_REQUESTED_REATTEMPT",
        "payment_mode": "COD",
        "cod_amount": 849.0,
        "customer_name": "Ananya Iyer (Sample)",
        "phone": "9876500002",
        "pincode": "600001",
        "city": "Chennai",
        "address": "18 Anna Salai, Near Central (Sample Address)",
        "preferred_language": "english",
        "attempt_count": 1,
        "ndr_status": "closed",
        "conversation_status": "resolved",
        "resolution_type": "schedule_reattempt",
        "messages": [
            ("agent", "Hello Ananya, we could not complete delivery for AWB SAMPLE-AWB-1002. When would you like a reattempt?", "english"),
            ("customer", "Please confirm tomorrow afternoon.", "english"),
            ("agent", "Your reattempt request has been recorded. [Local Sample Mode] Action simulated locally (not sent to live TMS).", "english"),
        ],
        "action": {
            "action_type": "schedule_reattempt",
            "action_status": "simulated_local_sample",
            "note": "SIMULATED — LOCAL SAMPLE reattempt scheduled for afternoon slot.",
        },
        "updated_at": "2026-12-26T09:15:00Z",
    },
    {
        "awb": "SAMPLE-AWB-1003",
        "status": "ndr",
        "ndr_reason": "Incomplete address",
        "reason_code": "INCOMPLETE_ADDRESS",
        "payment_mode": "COD",
        "cod_amount": 1599.0,
        "customer_name": "Karthik Subramanian (Sample)",
        "phone": "9876500003",
        "pincode": "600001",
        "city": "Chennai",
        "address": "No 7, T Nagar Main Road, Opp Metro (Sample Address)",
        "preferred_language": "tamil",
        "attempt_count": 2,
        "ndr_status": "closed",
        "conversation_status": "resolved",
        "resolution_type": "update_address",
        "messages": [
            ("agent", "வணக்கம் Karthik, உங்கள் ஆர்டர் (SAMPLE-AWB-1003) முகவரி முழுமையற்றதால் டெலிவரி செய்ய முடியவில்லை. சரியான முகவரியை பகிரவும்.", "tamil"),
            ("customer", "No 7, T Nagar Main Road, Opp Metro, 600001. Confirm update.", "tamil"),
            ("agent", "முகவரி புதுப்பிக்கப்பட்டது. [உள்ளூர் மாதிரி பயன்முறை] செயல் உள்ளூரில் உருவகப்படுத்தப்பட்டது.", "tamil"),
        ],
        "action": {
            "action_type": "update_address",
            "action_status": "simulated_local_sample",
            "note": "SIMULATED — LOCAL SAMPLE pincode 600001 verified serviceable & address updated.",
        },
        "updated_at": "2026-12-25T16:40:00Z",
    },
    {
        "awb": "SAMPLE-AWB-1004",
        "status": "reattempt_scheduled",
        "ndr_reason": "Customer requested prepaid conversion",
        "reason_code": "PAYMENT_MODE_CHANGE",
        "payment_mode": "PREPAID",
        "cod_amount": 0.0,
        "customer_name": "Rohan Gupta (Sample)",
        "phone": "9876500004",
        "pincode": "110001",
        "city": "New Delhi",
        "address": "Block B, Connaught Place (Sample Address)",
        "preferred_language": "hindi",
        "attempt_count": 1,
        "ndr_status": "closed",
        "conversation_status": "resolved",
        "resolution_type": "change_payment_mode",
        "messages": [
            ("agent", "नमस्ते Rohan, आपके ऑर्डर (SAMPLE-AWB-1004) की डिलीवरी पूरी नहीं हो सकी। आप कैसे सहायता चाहते हैं?", "hindi"),
            ("customer", "मुझे COD से Prepaid में बदलना है, कृपया कन्फर्म करें।", "hindi"),
            ("agent", "आपका अनुरोध दर्ज हो गया है। [लोकल सैंपल मोड] यह एक्शन लोकल रूप से सिमुलेट किया गया है।", "hindi"),
        ],
        "action": {
            "action_type": "change_payment_mode",
            "action_status": "simulated_local_sample",
            "note": "SIMULATED — LOCAL SAMPLE COD converted to PREPAID.",
        },
        "updated_at": "2026-12-25T15:10:00Z",
    },
    {
        "awb": "SAMPLE-AWB-1005",
        "status": "rto_confirmed",
        "ndr_reason": "Customer refused delivery",
        "reason_code": "CUSTOMER_REFUSED",
        "payment_mode": "COD",
        "cod_amount": 699.0,
        "customer_name": "Meera Nair (Sample)",
        "phone": "9876500005",
        "pincode": "122001",
        "city": "Gurugram",
        "address": "Flat 402, DLF Phase 2 (Sample Address)",
        "preferred_language": "english",
        "attempt_count": 2,
        "ndr_status": "closed",
        "conversation_status": "resolved",
        "resolution_type": "confirm_rto",
        "messages": [
            ("agent", "Hello Meera, delivery for AWB SAMPLE-AWB-1005 was marked refused. Would you like to return it or reschedule?", "english"),
            ("customer", "Yes, please confirm return to origin (RTO).", "english"),
            ("agent", "RTO request recorded. [Local Sample Mode] Action simulated locally (not sent to live TMS).", "english"),
        ],
        "action": {
            "action_type": "confirm_rto",
            "action_status": "simulated_local_sample",
            "note": "SIMULATED — LOCAL SAMPLE RTO confirmed.",
        },
        "updated_at": "2026-12-25T11:30:00Z",
    },
    {
        "awb": "SAMPLE-AWB-1006",
        "status": "ndr",
        "ndr_reason": "Customer refused at doorstep",
        "reason_code": "CUSTOMER_REFUSED",
        "payment_mode": "COD",
        "cod_amount": 1149.0,
        "customer_name": "Neha Sharma (Sample)",
        "phone": "9876500006",
        "pincode": "110001",
        "city": "New Delhi",
        "address": "C-14, Lajpat Nagar (Sample Address)",
        "preferred_language": "hindi",
        "attempt_count": 1,
        "ndr_status": "open",
        "conversation_status": "open",
        "resolution_type": None,
        "messages": [
            ("agent", "नमस्ते Neha, आपके ऑर्डर (SAMPLE-AWB-1006) की डिलीवरी स्वीकार नहीं की गई। क्या आप इसे वापस करना चाहती हैं?", "hindi"),
            ("customer", "अभी पक्का नहीं है, शाम को बताऊँगी।", "hindi"),
        ],
        "action": {
            "action_type": "confirm_rto",
            "action_status": "pending_confirmation",
            "note": "Awaiting explicit customer confirmation before RTO.",
        },
        "updated_at": "2026-12-26T08:45:00Z",
    },
    {
        "awb": "SAMPLE-AWB-1007",
        "status": "ndr",
        "ndr_reason": "Phone unreachable",
        "reason_code": "PHONE_UNREACHABLE",
        "payment_mode": "COD",
        "cod_amount": 2199.0,
        "customer_name": "Vikram Singh (Sample)",
        "phone": "9876500007",
        "pincode": "122001",
        "city": "Gurugram",
        "address": "Tower C, Sohna Road (Sample Address)",
        "preferred_language": "hinglish",
        "attempt_count": 3,
        "ndr_status": "open",
        "conversation_status": "human_takeover",
        "resolution_type": "human_takeover",
        "messages": [
            ("agent", "Namaste Vikram, delivery partner aapko reach nahi kar paaye. Kya alternate slot prefer karenge?", "hinglish"),
            ("customer", "Mujhe direct support agent se baat karni hai.", "hinglish"),
            ("human", "Hi Vikram, operations operator here. I am checking your hub dispatch status now.", "english"),
        ],
        "action": {
            "action_type": "human_takeover",
            "action_status": "completed",
            "note": "Human operator took over; AI auto-replies paused.",
        },
        "updated_at": "2026-12-26T07:20:00Z",
    },
    {
        "awb": "SAMPLE-AWB-1008",
        "status": "ndr",
        "ndr_reason": "Customer unavailable",
        "reason_code": "CUSTOMER_UNAVAILABLE",
        "payment_mode": "COD",
        "cod_amount": 499.0,
        "customer_name": "Kabir Mehta (Sample)",
        "phone": "9876500008",
        "pincode": "110001",
        "city": "New Delhi",
        "address": "22 Karol Bagh (Sample Address)",
        "preferred_language": "english",
        "attempt_count": 1,
        "ndr_status": "closed",
        "conversation_status": "closed",
        "resolution_type": "opt_out",
        "opt_out": True,
        "messages": [
            ("agent", "Hello Kabir, we could not deliver AWB SAMPLE-AWB-1008. When should we reattempt?", "english"),
            ("customer", "STOP", "english"),
            ("agent", "You have been opted out of further delivery updates for this order. We will not send more automated messages. Thank you.", "english"),
        ],
        "action": {
            "action_type": "opt_out",
            "action_status": "simulated_local_sample",
            "note": "SIMULATED — LOCAL SAMPLE opt-out recorded deterministically.",
        },
        "updated_at": "2026-12-24T18:00:00Z",
    },
]

SAMPLE_PINCODES: dict[str, dict[str, Any]] = {
    "122001": {"pincode": "122001", "serviceable": True, "cod_available": True, "city": "Gurugram", "state": "Haryana"},
    "600001": {"pincode": "600001", "serviceable": True, "cod_available": True, "city": "Chennai", "state": "Tamil Nadu"},
    "110001": {"pincode": "110001", "serviceable": True, "cod_available": False, "city": "New Delhi", "state": "Delhi"},
}


def _wrap(payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "is_sample_data": True,
        "data_source": "local_sample",
        "notice": SAMPLE_NOTICE,
        **payload,
    }


def sample_list_ndr(status: str = "open", page: int = 1, per_page: int = 50) -> dict[str, Any]:
    filtered = [s for s in SAMPLE_SHIPMENTS if s["ndr_status"] == status]
    start = (page - 1) * per_page
    end = start + per_page
    items = filtered[start:end]
    next_page = page + 1 if end < len(filtered) else None
    return _wrap({
        "status": status,
        "page": page,
        "per_page": per_page,
        "total": len(filtered),
        "next_page": next_page,
        "items": items,
    })


def sample_get_ndr(awb: str) -> dict[str, Any] | None:
    target = awb.strip().upper()
    for item in SAMPLE_SHIPMENTS:
        if item["awb"].upper() == target:
            return _wrap({"status_bucket": item["ndr_status"], "ndr": item})
    return None


def sample_get_shipment(awb: str) -> dict[str, Any] | None:
    target = awb.strip().upper()
    for item in SAMPLE_SHIPMENTS:
        if item["awb"].upper() == target:
            return _wrap({"shipment": item})
    return None


def sample_get_pincode(pincode: str) -> dict[str, Any]:
    cleaned = pincode.strip()
    record = SAMPLE_PINCODES.get(
        cleaned,
        {"pincode": cleaned, "serviceable": False, "cod_available": False, "city": None, "state": None},
    )
    return _wrap(record)
