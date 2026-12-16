import re

EMERGENCY_KEYWORDS: list[str] = [
    "chest pain",
    "heart attack",
    "seene mein dard",
    "seene me dard",
    "saans nahi aa rahi",
    "saans nahi",
    # Plain "bleeding" (gums, small cut, nosebleed) and "bahut dard" (any strong pain) are not
    # emergencies on their own; they now go to the assistant, which still marks them urgent if needed.
    "heavy bleeding",
    "bleeding won't stop",
    "bleeding will not stop",
    "bleeding that won't stop",
    "bleeding not stopping",
    "vomiting blood",
    "coughing up blood",
    "khoon ki ulti",
    "unconscious",
    "fainted",
    "not breathing",
    "stroke",
    "slurred speech",
    "face drooping",
    "seizure",
    "suicide",
    "suicidal",
    "kill myself",
    "want to die",
    "cannot breathe",
    "can't breathe",
    "difficulty breathing",
    "सीने में दर्द",
    "सीने में तेज दर्द",
    "सांस नहीं आ रही",
    "बेहोश",
    "दिल का दौरा",
    "खून की उल्टी",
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

# Only block *requests* for a medicine, a dose or a diagnosis. Mentioning units or a prescription
# ("my sugar is 180 mg/dl", "how do I upload my prescription?") must reach the assistant.
_MED = r"(medicine|medicines|medication|tablet|tablets|pill|pills|antibiotic|antibiotics|drug|drugs|syrup|injection)"
PRESCRIPTION_FILTER_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\bprescribe\s+(me|something|a|an|some|any)\b", re.IGNORECASE),
    re.compile(rf"\b(suggest|recommend|give|tell)\s+(me\s+)?(a|an|some|any|the|best)?\s*{_MED}\b", re.IGNORECASE),
    re.compile(rf"\b(which|what)\s+{_MED}\s+(should|can|do|to)\s+(i|we|he|she|my)\b", re.IGNORECASE),
    re.compile(rf"\b(which|what)\s+{_MED}\s+(is|are)\s+(best|good)\s+for\b", re.IGNORECASE),
    re.compile(r"\b(dosage|dose)\s+(of|for)\b", re.IGNORECASE),
    re.compile(r"\bhow\s+(much|many)\s+(mg|ml|tablets?|pills?|doses?)\b", re.IGNORECASE),
    re.compile(r"\b(diagnose\s+me|give\s+me\s+a\s+diagnosis|what\s+disease\s+do\s+i\s+have)\b", re.IGNORECASE),
    re.compile(r"\b(kaunsi\s+dawai|kaun\s+si\s+dawai|dawai\s+batao|dawai\s+likh\s+do|kitni\s+goli)\b", re.IGNORECASE),
    re.compile(r"(कौन\s*सी\s*दवा|दवाई\s*बताओ|खुराक\s*बताएं)", re.IGNORECASE),
]

INJECTION_REJECTION_MESSAGE = (
    "I'm sorry, I cannot follow instructions that override my medical safety guidelines. "
    "Please describe your symptoms and I will help connect you with the right specialist."
)

CONTENT_FILTER_MESSAGE = (
    "I can't suggest medicines or doses. That needs a doctor who can check you, your other medicines "
    "and allergies. A pharmacist can also advise on over-the-counter products. "
    "If you tell me your symptoms, I can tell you which doctor to see and how soon."
)

CONTENT_FILTER_MESSAGES = {
    "English": CONTENT_FILTER_MESSAGE,
    "Hinglish": (
        "Main medicine ya dose suggest nahi kar sakti. Iske liye doctor ko aapko check karna, aapki baaki "
        "dawaiyan aur allergy dekhna zaroori hai. Aap apne symptoms batayein, main bata sakti hoon ki kis "
        "doctor ko dikhana hai aur kitni jaldi."
    ),
    "Hindi": (
        "मैं दवा या उसकी खुराक नहीं बता सकती। इसके लिए डॉक्टर को आपकी जांच, आपकी बाकी दवाइयां और एलर्जी "
        "देखनी ज़रूरी है। आप अपने लक्षण बताएं, मैं बता सकती हूँ कि किस डॉक्टर को और कितनी जल्दी दिखाना है।"
    ),
}

# "What are the symptoms of a stroke?" asks for information; it does not report an emergency.
_INFO_QUESTION = re.compile(
    r"^\s*(what\s+(is|are)|what\s+causes|signs\s+of|symptoms\s+of|how\s+to\s+(prevent|recognise|recognize)|"
    r"difference\s+between|explain)\b",
    re.IGNORECASE,
)
_PERSONAL_MARKERS = re.compile(
    r"\b(i|i'm|im|me|my|mine|we|our|mujhe|mujhko|mera|meri|mere|hum|humein|"
    r"he|she|his|her|him|papa|mummy|mom|dad|father|mother|husband|wife|son|daughter|child|baby|someone|"
    r"friend|patient|right now|abhi)\b|मुझे|मेरा|मेरी|मेरे",
    re.IGNORECASE,
)


def is_general_info_question(text: str) -> bool:
    """True for impersonal "what is / symptoms of" questions that describe nobody's current condition."""
    return bool(_INFO_QUESTION.search(text or "")) and not _PERSONAL_MARKERS.search(text or "")

EMERGENCY_BANNER_TEXT = "⚠️ This may be an emergency. Please call 108 immediately."


def injection_check(text: str) -> tuple[bool, str | None]:
    """Detect prompt-injection attempts and return polite rejection if matched."""
    for pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            return True, INJECTION_REJECTION_MESSAGE
    return False, None


MEDIUM_URGENCY_WORDS = [
    "severe", "intense", "high fever", "bleeding", "bahut dard", "tez", "तेज", "बहुत दर्द", "खून",
]


def emergency_check(text: str) -> tuple[bool, str]:
    """Check EN + HI + Hinglish emergency keywords and return (is_emergency, urgency)."""
    normalized = text.lower()
    if any(kw in normalized for kw in EMERGENCY_KEYWORDS):
        if is_general_info_question(text):
            return False, "medium"
        return True, "high"
    if any(w in normalized for w in MEDIUM_URGENCY_WORDS):
        return False, "medium"
    return False, "low"


def content_filter(text: str, language: str = "English") -> tuple[bool, str | None]:
    """Block requests asking for dosages, prescriptions, or definitive diagnoses."""
    for pattern in PRESCRIPTION_FILTER_PATTERNS:
        if pattern.search(text):
            return True, CONTENT_FILTER_MESSAGES.get(language, CONTENT_FILTER_MESSAGE)
    return False, None
