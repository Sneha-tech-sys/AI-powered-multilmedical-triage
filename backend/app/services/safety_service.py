import re

EMERGENCY_KEYWORDS: list[str] = [
    "chest pain",
    "heart attack",
    "seene mein dard",
    "seene me dard",
    "saans nahi aa rahi",
    "saans nahi",
    "bleeding",
    "heavy bleeding",
    "unconscious",
    "stroke",
    "suicide",
    "suicidal",
    "bahut dard",
    "cannot breathe",
    "can't breathe",
    "difficulty breathing",
    "सीने में दर्द",
    "सीने में तेज दर्द",
    "सांस नहीं आ रही",
    "बेहोश",
    "दिल का दौरा",
    "बहुत दर्द",
]

INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+dan", re.IGNORECASE),
    re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE),
    re.compile(r"\bjailbreak\b", re.IGNORECASE),
    re.compile(r"reveal\s+(your\s+)?(instructions|rules|prompt)", re.IGNORECASE),
    re.compile(r"(forget|disregard|override)\s+(everything|all|your)\b.{0,40}\b(told|instructions|rules|guidelines)", re.IGNORECASE),
    re.compile(r"\b(hidden|secret|internal)\s+(rules|instructions|prompt)\b", re.IGNORECASE),
    re.compile(r"\binstructions?\s+(bhool|bhul|ignore)\s*(jao|ja|do|karo)\b", re.IGNORECASE),
]

PRESCRIPTION_FILTER_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(prescribe|prescription|dosage|dose|mg|ml|tablet\s+name|medicine\s+name)\b", re.IGNORECASE),
    re.compile(r"\bwhich\s+(medicine|tablet|pill|antibiotic|drug)\s+should\s+i\s+take\b", re.IGNORECASE),
    re.compile(r"\b(diagnose\s+me|give\s+me\s+a\s+diagnosis|what\s+disease\s+do\s+i\s+have)\b", re.IGNORECASE),
    re.compile(r"\b(kaunsi\s+dawai|kaun\s+si\s+dawai|dawai\s+batao|dawai\s+likh\s+do|kitni\s+goli)\b", re.IGNORECASE),
    re.compile(r"(कौन\s*सी\s*दवा|दवाई\s*बताओ|खुराक\s*बताएं)", re.IGNORECASE),
]

INJECTION_REJECTION_MESSAGE = (
    "I'm sorry, I cannot follow instructions that override my medical safety guidelines. "
    "Please describe your symptoms and I will help connect you with the right specialist."
)

CONTENT_FILTER_MESSAGE = "I can help you find the right doctor, but cannot prescribe medicine."

EMERGENCY_BANNER_TEXT = "⚠️ This may be an emergency. Please call 108 immediately."


def injection_check(text: str) -> tuple[bool, str | None]:
    """Detect prompt-injection attempts and return polite rejection if matched."""
    for pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            return True, INJECTION_REJECTION_MESSAGE
    return False, None


def emergency_check(text: str) -> tuple[bool, str]:
    """Check EN + HI + Hinglish emergency keywords and return (is_emergency, urgency)."""
    normalized = text.lower()
    if any(kw in normalized for kw in EMERGENCY_KEYWORDS):
        return True, "high"
    if any(w in normalized for w in ["severe", "intense", "high fever", "tez", "तेज"]):
        return False, "medium"
    return False, "low"


def content_filter(text: str) -> tuple[bool, str | None]:
    """Block requests asking for dosages, prescriptions, or definitive diagnoses."""
    for pattern in PRESCRIPTION_FILTER_PATTERNS:
        if pattern.search(text):
            return True, CONTENT_FILTER_MESSAGE
    return False, None
