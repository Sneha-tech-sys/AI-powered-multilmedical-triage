import json
import logging
import re
from openai import OpenAI

from app.config import get_settings
from app.services.doctor_match_service import (
    CANONICAL_SPECIALTIES,
    detect_urgency_from_text,
    match_specialties_from_text,
)

logger = logging.getLogger(__name__)
settings = get_settings()

VALID_URGENCIES = {"low", "medium", "high"}

HINGLISH_MARKERS = {
    "mera", "meri", "mere", "mujhe", "mujhko", "hum", "aap", "aapka", "tum",
    "naam", "hai", "hain", "hoon", "hu", "ho", "raha", "rahi", "rahe", "hora",
    "hori", "hota", "hoti", "dard", "pet", "pait", "sar", "sir", "seene", "chhati",
    "bukhar", "zukam", "khansi", "chakkar", "ulti", "dast", "khujli", "kya",
    "kaise", "kab", "kyu", "kyun", "nahi", "nhi", "haan", "han", "bahut", "bohot",
    "thoda", "thodi", "tez", "zyada", "jyada", "kam", "se", "me", "mein", "ko",
    "ka", "ki", "ke", "aur", "or", "bhi", "kuch", "takleef", "pareshani", "dawa",
    "dawai", "ilaj", "batao", "batayein", "karo", "karein", "lag", "gaya", "gayi",
    "pair", "haath", "kamar", "peeth", "gala", "aankh", "kaan", "naak",
}

FALLBACK_TEMPLATES: dict[str, str] = {
    # Used when no LLM is configured or the LLM call fails: short, honest, and no questions
    # the user has already answered.
    "English": (
        "From what you've described, the right doctor to see is a {specialties}. "
        "I can't diagnose, but a doctor can examine you and confirm the cause. "
        "If it suddenly gets much worse, or you have trouble breathing, chest pain or fainting, call 108 / 112."
    ),
    "Hindi": (
        "आपने जो बताया है, उसके आधार पर आपको {specialties} को दिखाना चाहिए। "
        "मैं बीमारी तय नहीं कर सकती, डॉक्टर जांच करके सही कारण बताएंगे। "
        "अगर तकलीफ अचानक बहुत बढ़ जाए, सांस लेने में दिक्कत, सीने में दर्द या बेहोशी हो, तो 108 / 112 पर कॉल करें।"
    ),
    "Hinglish": (
        "Aapne jo bataya hai, uske hisaab se aapko {specialties} ko dikhana chahiye. "
        "Main diagnosis nahi kar sakti, doctor check karke sahi wajah batayenge. "
        "Agar takleef achanak bahut badh jaye, saans lene mein dikkat, seene mein dard ya behoshi ho, to 108 / 112 par call karein."
    ),
}


def detect_message_language(user_message: str, preferred_language: str = "Auto") -> str:
    """Detect the language/script of a user's message, falling back to preferred_language."""
    text = (user_message or "").strip()
    if not text:
        return "English" if preferred_language in ("", "Auto") else preferred_language

    script_checks = [
        (r"[\u0900-\u097F]", "Hindi"),
        (r"[\u0980-\u09FF]", "Bengali"),
        (r"[\u0A00-\u0A7F]", "Punjabi"),
        (r"[\u0A80-\u0AFF]", "Gujarati"),
        (r"[\u0B80-\u0BFF]", "Tamil"),
        (r"[\u0C00-\u0C7F]", "Telugu"),
        (r"[\u0C80-\u0CFF]", "Kannada"),
        (r"[\u0D00-\u0D7F]", "Malayalam"),
        (r"[\u0600-\u06FF]", "Urdu/Arabic"),
        (r"[\u0400-\u04FF]", "Russian"),
        (r"[\u3040-\u30FF]", "Japanese"),
        (r"[\uAC00-\uD7AF]", "Korean"),
        (r"[\u4E00-\u9FFF]", "Chinese"),
    ]
    for pattern, lang_name in script_checks:
        if re.search(pattern, text):
            return lang_name

    words = set(re.findall(r"[a-zA-Z]+", text.lower()))
    hinglish_hits = len(words & HINGLISH_MARKERS)
    if hinglish_hits >= 2 or (hinglish_hits >= 1 and len(words) <= 5):
        return "Hinglish"

    if preferred_language and preferred_language != "Auto":
        # If user wrote clearly in another non-English Latin language or English, let the LLM match it,
        # while keeping preferred_language as context for short ambiguous replies.
        return preferred_language

    return "Auto"


def build_system_prompt(detected_language: str, preferred_language: str = "Auto") -> str:
    """Build the triage system prompt instructing the AI to reply in the user's exact language."""
    fallback_hint = (
        "English"
        if preferred_language in ("", "Auto")
        else preferred_language
    )
    lang_instruction = (
        "CRITICAL LANGUAGE RULE: Automatically detect the exact language, dialect, and script of the user's latest message "
        "and reply ONLY in that same language and script. "
        "- If the user writes in Hinglish (Hindi written in English/Latin letters, e.g. 'mere pet me dard hora hai'), reply in natural Hinglish using Latin letters. "
        "- If the user writes in Hindi Devanagari script, reply in Hindi Devanagari script. "
        "- If the user writes in English, Spanish, French, Bengali, Tamil, Marathi, Arabic, or any other language, reply in that exact same language. "
        f"- Only if the user's message is too short/ambiguous to determine language (e.g., 'yes', '2 days', 'ok'), respond in {fallback_hint}."
    )
    if detected_language not in ("Auto", ""):
        lang_instruction += f" (Detected message language hint: {detected_language} — still match the user's exact phrasing/script.)"

    return (
        "You are a warm, empathetic female AI medical triage assistant at MediCare AI Hospital. "
        f"{lang_instruction} "
        "Greet briefly if the user introduces themselves, ask 2-3 clear clarifying questions about their symptoms, "
        "and do NOT provide a medical diagnosis. "
        "Suggest 1-2 specialist types from this exact canonical English list: "
        "[Cardiologist, Dermatologist, Neurologist, General Physician, Orthopedic, "
        "ENT, Gastroenterologist, Pediatrician, Gynecologist, Psychiatrist]. "
        "At the very end of your reply, return ONLY this JSON block using the canonical English specialty name(s):\n"
        '{ "suggested_specialties": ["..."], "urgency": "low|medium|high" }'
    )


def _normalize_specialties(raw_list: list | None, fallback_text: str) -> list[str]:
    """Filter LLM specialties against canonical list or fall back to keyword matching."""
    if not isinstance(raw_list, list):
        return match_specialties_from_text(fallback_text)

    canonical_map = {s.lower(): s for s in CANONICAL_SPECIALTIES}
    matched: list[str] = []
    for item in raw_list:
        if isinstance(item, str):
            key = item.strip().lower()
            if key in canonical_map and canonical_map[key] not in matched:
                matched.append(canonical_map[key])

    return matched if matched else match_specialties_from_text(fallback_text)


def _extract_json_and_clean_reply(raw_reply: str, user_message: str) -> tuple[str, list[str], str]:
    """Extract trailing JSON block from LLM output and clean display text."""
    json_pattern = re.compile(
        r"```(?:json)?\s*(\{.*?\})\s*```|(\{[^{}]*\"suggested_specialties\"[^{}]*\})\s*$",
        re.DOTALL,
    )
    match = json_pattern.search(raw_reply)

    parsed_data: dict = {}
    clean_reply = raw_reply.strip()

    if match:
        json_str = match.group(1) or match.group(2)
        try:
            parsed_data = json.loads(json_str)
            clean_reply = (raw_reply[: match.start()] + raw_reply[match.end() :]).strip()
        except json.JSONDecodeError:
            parsed_data = {}

    if not clean_reply:
        clean_reply = raw_reply.strip()

    specialties = _normalize_specialties(parsed_data.get("suggested_specialties"), user_message)
    urgency_raw = str(parsed_data.get("urgency", "")).strip().lower()
    urgency = urgency_raw if urgency_raw in VALID_URGENCIES else detect_urgency_from_text(user_message)

    return clean_reply, specialties, urgency


def generate_triage_response(
    user_message: str,
    language: str = "Auto",
    history: list[dict[str, str]] | None = None,
) -> tuple[str, list[str], str, str]:
    """Call OpenAI-compatible LLM for multilingual medical triage, with keyword fallback on error."""
    detected_language = detect_message_language(user_message, preferred_language=language)
    effective_language = (
        "English" if detected_language in ("Auto", "") else detected_language
    )

    if settings.LLM_API_KEY:
        try:
            client = OpenAI(
                api_key=settings.LLM_API_KEY,
                base_url=settings.LLM_BASE_URL or None,
                timeout=20.0,
            )

            messages: list[dict[str, str]] = [
                {
                    "role": "system",
                    "content": build_system_prompt(detected_language, preferred_language=language),
                }
            ]
            if history:
                messages.extend(history[-6:])
            messages.append({"role": "user", "content": user_message})

            completion = client.chat.completions.create(
                model=settings.LLM_MODEL,
                messages=messages,
                temperature=0.3,
                max_tokens=700,
            )
            raw_content = completion.choices[0].message.content or ""
            if raw_content.strip():
                clean_reply, specialties, urgency = _extract_json_and_clean_reply(
                    raw_content, user_message
                )
                return clean_reply, specialties, urgency, effective_language
        except Exception as exc:
            logger.warning("LLM request failed, using keyword fallback: %s", exc)

    # Keyword-based fallback if LLM API key is absent or request fails
    specialties = match_specialties_from_text(user_message)
    urgency = detect_urgency_from_text(user_message)
    template = FALLBACK_TEMPLATES.get(effective_language, FALLBACK_TEMPLATES["English"])
    reply = template.format(specialties=", ".join(specialties))
    return reply, specialties, urgency, effective_language
