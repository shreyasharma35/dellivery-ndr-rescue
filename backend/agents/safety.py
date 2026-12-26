"""Deterministic safety guardrails, language detection, and fallback replies."""

import re

from schemas.agent import AgentDecision, SupportedLanguage

_OPT_OUT_PATTERNS = re.compile(
    r"\b("
    r"stop|unsubscribe|opt[\s\-]?out|do not message|don't message|stop messaging|"
    r"band karo|message mat karo|msg mat karo"
    r")\b",
    re.IGNORECASE,
)

_OPT_OUT_SUBSTRINGS = (
    "நிறுத்து",
    "நிறுத்தவும்",
    "செய்தி வேண்டாம்",
)

_TAMIL_RANGE = re.compile(r"[\u0B80-\u0BFF]")
_DEVANAGARI_RANGE = re.compile(r"[\u0900-\u097F]")
_HINGLISH_WORDS = re.compile(
    r"\b("
    r"kal|aaj|parso|bhej|bhejo|bhejna|delivery|ghar|nahi|nhi|mera|meri|mere|"
    r"haan|han|ji|karo|kardo|karna|subah|shaam|dopahar|address|pata|paisa|"
    r"waapis|wapas|cancel|refuse|khol|milenge|rahenge|aa|jana|pahunch"
    r")\b",
    re.IGNORECASE,
)

_FORBIDDEN_PROMISE_PATTERNS = (
    re.compile(r"\b(full refund|guarantee(?:d)? refund|promise(?:d)? refund|refund approved|we will refund)\b", re.IGNORECASE),
    re.compile(r"\b(\d+%\s*(?:off|discount)|special discount|cashback|free delivery voucher|coupon code)\b", re.IGNORECASE),
)

_OPT_OUT_REPLIES: dict[SupportedLanguage, str] = {
    "english": "You have been opted out of further delivery updates for this order. We will not send more automated messages. Thank you.",
    "hindi": "आपको इस ऑर्डर के ऑटोमेटेड डिलीवरी संदेशों से ऑप्ट-आउट कर दिया गया है। अब हम आपको आगे संदेश नहीं भेजेंगे। धन्यवाद।",
    "hinglish": "Aapko is order ke automated delivery messages se opt-out kar diya gaya hai. Ab hum aage messages nahi bhejenge. Thank you.",
    "tamil": "இந்த ஆர்டருக்கான தானியங்கி டெலிவரி செய்திகளிலிருந்து நீங்கள் விலக்கப்பட்டுள்ளீர்கள். இனி செய்திகள் அனுப்பமாட்டோம். நன்றி.",
}

_FALLBACK_REPLIES: dict[SupportedLanguage, str] = {
    "english": "Thank you for your message. Our automated assistant is temporarily unavailable, so I have noted your request for our delivery support team to review shortly. Could you confirm if you prefer a reattempt, an address update, or returning the order?",
    "hindi": "आपके संदेश के लिए धन्यवाद। हमारा ऑटोमेटेड असिस्टेंट अभी अस्थायी रूप से अनुपलब्ध है। मैंने आपका अनुरोध हमारी सपोर्ट टीम के लिए नोट कर लिया है। कृपया बताएं क्या आप री-अटेम्प्ट, पता अपडेट, या ऑर्डर वापस करना चाहते हैं?",
    "hinglish": "Aapke message ke liye thank you. Hamara automated assistant abhi temporarily unavailable hai. Maine aapka request support team ke liye note kar liya hai. Kya aap reattempt, address update, ya order return (RTO) chahte hain?",
    "tamil": "உங்கள் செய்திக்கு நன்றி. எங்கள் தானியங்கி உதவியாளர் தற்காலிகமாக கிடைக்கவில்லை. உங்கள் கோரிக்கையை ஆதரவு குழுவுக்காக குறித்துள்ளேன். மீண்டும் டெலிவரி முயற்சி, முகவரி மாற்றம், அல்லது ஆர்டர் திருப்பி அனுப்புதல் எது வேண்டும் என உறுதிப்படுத்துங்கள்?",
}

_OPENING_TEMPLATES: dict[SupportedLanguage, str] = {
    "english": "Hello {name}, we could not complete the delivery for your order (AWB: {awb}) due to: {reason}. Could you please tell us when you are available for a reattempt or share any address/landmark correction?",
    "hindi": "नमस्ते {name}, आपके ऑर्डर (AWB: {awb}) की डिलीवरी इस कारण पूरी नहीं हो सकी: {reason}। कृपया बताएं कि आप दोबारा डिलीवरी के लिए कब उपलब्ध हैं या पता/लैंडमार्क में कोई सुधार है?",
    "hinglish": "Namaste {name}, aapke order (AWB: {awb}) ki delivery is reason se nahi ho saki: {reason}. Please batayein aap reattempt ke liye kab available hain ya koi address/landmark correction share karna chahte hain?",
    "tamil": "வணக்கம் {name}, உங்கள் ஆர்டர் (AWB: {awb}) பின்வரும் காரணத்தால் டெலிவரி செய்ய முடியவில்லை: {reason}. மீண்டும் டெலிவரிக்கு எப்போது கிடைப்பீர்கள் அல்லது முகவரி/அடையாள மாற்றம் உள்ளதா என்பதை தெரிவிக்கவும்.",
}


def is_opt_out_message(text: str) -> bool:
    """Return True if the customer explicitly asked to stop/opt out."""
    if not text:
        return False
    cleaned = text.strip()
    if _OPT_OUT_PATTERNS.search(cleaned):
        return True
    return any(phrase in cleaned for phrase in _OPT_OUT_SUBSTRINGS)


def detect_language(text: str, fallback: SupportedLanguage = "english") -> SupportedLanguage:
    """Lightweight deterministic language detection for English, Hindi, Hinglish, and Tamil."""
    if not text or not text.strip():
        return fallback
    if _TAMIL_RANGE.search(text):
        return "tamil"
    if _DEVANAGARI_RANGE.search(text):
        return "hindi"
    if len(_HINGLISH_WORDS.findall(text)) >= 2:
        return "hinglish"
    if fallback in ("english", "hindi", "hinglish", "tamil"):
        return fallback
    return "english"


def sanitize_reply(reply_text: str, language: SupportedLanguage) -> tuple[str, str | None]:
    """Ensure the agent reply never promises refunds, discounts, or cashback."""
    for pattern in _FORBIDDEN_PROMISE_PATTERNS:
        if pattern.search(reply_text):
            note = "Removed prohibited refund/discount promise from AI reply."
            safe_text = _FALLBACK_REPLIES.get(language, _FALLBACK_REPLIES["english"])
            return safe_text, note
    return reply_text.strip(), None


def build_opening_message(
    *,
    customer_name: str,
    awb: str,
    ndr_reason: str,
    language: SupportedLanguage = "english",
) -> str:
    template = _OPENING_TEMPLATES.get(language, _OPENING_TEMPLATES["english"])
    first_name = (customer_name or "Customer").strip().split()[0]
    return template.format(
        name=first_name,
        awb=awb,
        reason=ndr_reason or "delivery attempt unsuccessful",
    )


def build_opt_out_decision(language: SupportedLanguage) -> AgentDecision:
    return AgentDecision(
        reply_text=_OPT_OUT_REPLIES.get(language, _OPT_OUT_REPLIES["english"]),
        detected_language=language,
        intent="opt_out",
        action_type="opt_out",
        needs_confirmation=False,
        confirmed_by_customer=True,
        safety_notes="Deterministic opt-out triggered by customer STOP/opt-out request.",
        used_fallback=False,
    )


def build_fallback_decision(language: SupportedLanguage, reason: str) -> AgentDecision:
    return AgentDecision(
        reply_text=_FALLBACK_REPLIES.get(language, _FALLBACK_REPLIES["english"]),
        detected_language=language,
        intent="fallback",
        action_type="escalate_human",
        needs_confirmation=False,
        confirmed_by_customer=False,
        safety_notes=reason[:300],
        used_fallback=True,
    )
