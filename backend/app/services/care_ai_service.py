"""LLM helpers for elder care: report explainer, prescription reader, check-in companion, family summary.

Every helper has a deterministic fallback so features keep working without an LLM key.
"""
import base64
import io
import json
import logging
import re
from typing import Any

from openai import OpenAI

from app.config import get_settings

logger = logging.getLogger(__name__)

SAFETY_FOOTER = {
    "Hindi": "यह जानकारी केवल समझने के लिए है, निदान नहीं। कृपया अपने डॉक्टर से पुष्टि करें।",
    "Hinglish": "Ye sirf samajhne ke liye hai, diagnosis nahi. Kripya apne doctor se confirm karein.",
    "English": "This is for understanding only, not a diagnosis. Please confirm with your doctor.",
}


def _client() -> OpenAI | None:
    s = get_settings()
    if not s.LLM_API_KEY:
        return None
    return OpenAI(api_key=s.LLM_API_KEY, base_url=s.LLM_BASE_URL or None, timeout=45.0)


def _lang(language: str) -> str:
    return language if language in ("Hindi", "Hinglish", "English") else "English"


def _lang_rule(language: str) -> str:
    lang = _lang(language)
    if lang == "Hindi":
        return "Reply in simple Hindi (Devanagari script)."
    if lang == "Hinglish":
        return "Reply in simple Hinglish (Hindi written in Latin letters)."
    return "Reply in simple English."


def chat_completion(
    messages: list[dict[str, Any]], max_tokens: int = 700, model: str | None = None
) -> str | None:
    """Run one completion and return the text, or None on any failure."""
    client = _client()
    if client is None:
        return None
    s = get_settings()
    try:
        completion = client.chat.completions.create(
            model=model or s.LLM_MODEL,
            messages=messages,
            temperature=0.3,
            max_tokens=max_tokens,
        )
        return (completion.choices[0].message.content or "").strip() or None
    except Exception as exc:
        logger.warning("Care LLM call failed: %s", exc)
        return None


def _extract_json(text: str | None) -> Any:
    if not text:
        return None
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    candidate = m.group(1) if m else text
    start = min([i for i in (candidate.find("{"), candidate.find("[")) if i >= 0], default=-1)
    if start < 0:
        return None
    try:
        return json.loads(candidate[start:])
    except json.JSONDecodeError:
        end = max(candidate.rfind("}"), candidate.rfind("]"))
        try:
            return json.loads(candidate[start : end + 1])
        except json.JSONDecodeError:
            return None


def pdf_text(data: bytes, max_chars: int = 12000) -> str:
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(data))
        text = "\n".join((page.extract_text() or "") for page in reader.pages[:10])
        return text.strip()[:max_chars]
    except Exception as exc:
        logger.info("PDF text extraction failed: %s", exc)
        return ""


def _document_content(data: bytes, mime: str, instruction: str) -> list[dict[str, Any]] | None:
    """Build multimodal user content: image as data URL, PDF/text as extracted text."""
    if mime.startswith("image/"):
        b64 = base64.b64encode(data).decode("ascii")
        return [
            {"type": "text", "text": instruction},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}},
        ]
    if mime == "application/pdf":
        text = pdf_text(data)
    else:
        text = data.decode("utf-8", errors="ignore")[:12000]
    if not text.strip():
        return None
    return [{"type": "text", "text": f"{instruction}\n\n--- DOCUMENT TEXT ---\n{text}"}]


def explain_record(data: bytes, mime: str, language: str = "English") -> tuple[str, dict[str, Any]]:
    """Explain a lab report / prescription in plain language for an elderly patient."""
    lang = _lang(language)
    instruction = (
        "You are a kind medical report explainer for elderly patients in India. "
        f"{_lang_rule(lang)} Read this medical document and return ONLY JSON:\n"
        '{"document_type": "lab_report|prescription|discharge_summary|imaging|other", '
        '"summary": "3-6 short, simple sentences a 70-year-old can understand", '
        '"key_values": [{"name": "...", "value": "...", "reference": "...", "status": "normal|high|low|unknown"}], '
        '"medicines": [{"name": "...", "dosage": "...", "frequency": "..."}], '
        '"questions_for_doctor": ["..."]}\n'
        "Do not diagnose. Point out values outside the reference range gently. "
        "Use empty arrays when not applicable."
    )
    content = _document_content(data, mime, instruction)
    s = get_settings()
    if content is not None:
        raw = chat_completion(
            [{"role": "user", "content": content}],
            max_tokens=1200,
            model=s.LLM_VISION_MODEL or s.LLM_MODEL,
        )
        parsed = _extract_json(raw)
        if isinstance(parsed, dict) and parsed.get("summary"):
            summary = f"{parsed['summary'].strip()}\n\n{SAFETY_FOOTER[lang]}"
            return summary, parsed
        if raw:
            return f"{raw}\n\n{SAFETY_FOOTER[lang]}", {"summary": raw}

    fallback = {
        "Hindi": "रिपोर्ट सुरक्षित रूप से सेव हो गई है। AI व्याख्या अभी उपलब्ध नहीं है — कृपया इसे अपने डॉक्टर को दिखाएं।",
        "Hinglish": "Report safely save ho gayi hai. AI explanation abhi available nahi hai — kripya ise apne doctor ko dikhayein.",
        "English": "Your report has been saved securely. An AI explanation isn't available right now — please show it to your doctor.",
    }[lang]
    return fallback, {}


def extract_prescription(data: bytes, mime: str) -> list[dict[str, Any]]:
    """Read medicines and timings from a prescription photo/PDF; the patient confirms before saving."""
    instruction = (
        "Read this medical prescription. Return ONLY a JSON array of medicines:\n"
        '[{"name": "...", "dosage": "e.g. 500 mg / 1 tablet", '
        '"times": ["HH:MM", ...], "instructions": "e.g. after food", "duration_days": number|null}]\n'
        "Map frequency to 24h times: OD/once daily -> [\"09:00\"], BD/twice -> [\"09:00\",\"21:00\"], "
        "TDS/thrice -> [\"08:00\",\"14:00\",\"20:00\"], QID -> [\"08:00\",\"12:00\",\"16:00\",\"20:00\"], "
        "HS/bedtime -> [\"22:00\"], 1-0-1 -> [\"09:00\",\"21:00\"], 1-1-1 -> [\"08:00\",\"14:00\",\"20:00\"], "
        "0-0-1 -> [\"21:00\"], 1-0-0 -> [\"09:00\"]. Copy names exactly; never invent medicines. "
        "Return [] if unreadable."
    )
    content = _document_content(data, mime, instruction)
    if content is None:
        return []
    s = get_settings()
    raw = chat_completion(
        [{"role": "user", "content": content}],
        max_tokens=900,
        model=s.LLM_VISION_MODEL or s.LLM_MODEL,
    )
    parsed = _extract_json(raw)
    if isinstance(parsed, dict):
        parsed = parsed.get("medicines", [])
    if not isinstance(parsed, list):
        return []

    from app.services.care_service import normalize_time

    meds: list[dict[str, Any]] = []
    for item in parsed[:15]:
        if not isinstance(item, dict) or not str(item.get("name", "")).strip():
            continue
        times = [t for t in (normalize_time(str(x)) for x in item.get("times") or []) if t]
        duration = item.get("duration_days")
        meds.append(
            {
                "name": str(item["name"]).strip()[:150],
                "dosage": (str(item.get("dosage") or "").strip() or None),
                "times": sorted(set(times)) or ["09:00"],
                "instructions": (str(item.get("instructions") or "").strip() or None),
                "duration_days": int(duration) if isinstance(duration, (int, float)) and duration > 0 else None,
            }
        )
    return meds


LOW_MOOD_WORDS = re.compile(
    r"(akela|akeli|lonely|alone|udaas|udas|sad|depress|rona|ro raha|ro rahi|"
    r"neend nahi|can't sleep|cannot sleep|koi nahi|nobody|thak gaya|thak gayi|"
    r"अकेला|अकेली|उदास|नींद नहीं|कोई नहीं)",
    re.IGNORECASE,
)
SELF_HARM_WORDS = re.compile(
    r"(suicid|marna chahta|marna chahti|jeena nahi|end my life|kill myself|"
    r"मरना चाहता|मरना चाहती|जीना नहीं)",
    re.IGNORECASE,
)


def checkin_reply(name: str, mood: int, message: str, language: str = "Hinglish") -> tuple[str, list[str]]:
    """Warm companion reply to a daily check-in plus risk flags for caregivers."""
    lang = _lang(language)
    flags: list[str] = []
    text = message or ""
    if SELF_HARM_WORDS.search(text):
        flags.append("self_harm_risk")
    if mood <= 2 or LOW_MOOD_WORDS.search(text):
        flags.append("low_mood")
    if re.search(r"(dard|pain|chakkar|dizzy|gir gaya|gir gayi|fell|fall|दर्द|चक्कर|गिर)", text, re.IGNORECASE):
        flags.append("physical_complaint")

    if "self_harm_risk" in flags:
        crisis = {
            "Hindi": f"{name} जी, आप जो महसूस कर रहे हैं वह बहुत भारी है, और आप अकेले नहीं हैं। कृपया अभी Tele-MANAS हेल्पलाइन 14416 (24x7, मुफ़्त) पर बात करें या अपने परिवार को फ़ोन करें। मैंने आपके परिवार को सूचना भेज दी है।",
            "Hinglish": f"{name} ji, aap jo feel kar rahe hain wo bahut bhaari hai, aur aap akele nahi hain. Kripya abhi Tele-MANAS helpline 14416 (24x7, free) par baat karein ya apne parivaar ko call karein. Maine aapke parivaar ko inform kar diya hai.",
            "English": f"{name}, what you're feeling sounds really heavy, and you are not alone. Please talk to the Tele-MANAS helpline at 14416 (24x7, free) right now, or call your family. I've let your family know.",
        }[lang]
        return crisis, flags

    raw = chat_completion(
        [
            {
                "role": "system",
                "content": (
                    "You are 'Saathi', a warm, respectful companion for elderly people in India doing a daily check-in. "
                    f"{_lang_rule(lang)} Address the person respectfully by name with 'ji'. "
                    "Reply in 2-4 short sentences: acknowledge their feeling, offer one gentle, practical suggestion "
                    "(walk, water, call family, rest, light stretching, prayer/music), and end with a caring question. "
                    "Never diagnose or suggest medicines. If they mention pain or a fall, advise them to tell family or consult a doctor."
                ),
            },
            {"role": "user", "content": f"Name: {name}. Mood (1-5): {mood}. They said: {text or '(nothing)'}"},
        ],
        max_tokens=250,
    )
    if raw:
        return raw, flags

    templates = {
        "Hindi": {
            "low": f"{name} जी, आज मन थोड़ा भारी लग रहा है — यह बिल्कुल ठीक है। थोड़ा पानी पीजिए, और हो सके तो अपने किसी अपने से फ़ोन पर बात कीजिए। क्या मैं आपके परिवार को बता दूँ?",
            "ok": f"{name} जी, आपसे बात करके अच्छा लगा! आज थोड़ी देर टहलना और समय पर दवाई लेना न भूलें। आज आपका दिन कैसा बीता?",
        },
        "Hinglish": {
            "low": f"{name} ji, aaj mann thoda bhaari lag raha hai — ye bilkul theek hai. Thoda paani pijiye, aur ho sake to kisi apne se phone par baat kijiye. Kya main aapke parivaar ko bata doon?",
            "ok": f"{name} ji, aapse baat karke accha laga! Aaj thodi der tehalna aur samay par dawai lena na bhoolein. Aaj aapka din kaisa beeta?",
        },
        "English": {
            "low": f"{name}, it sounds like today feels a bit heavy — that's okay. Have some water, and if you can, call someone you love. Shall I let your family know?",
            "ok": f"Lovely to hear from you, {name}! Remember a short walk today and your medicines on time. How has your day been?",
        },
    }[lang]
    return templates["low" if "low_mood" in flags else "ok"], flags


def family_summary(overview: dict[str, Any], language: str = "English") -> str:
    """Short caregiver-facing summary of the patient's day and week."""
    lang = _lang(language)
    name = overview["patient"]["name"]
    counts = overview["dose_counts"]
    adh = overview["adherence"]["percent"]
    vitals = ", ".join(f"{v['label']} {v['display']} ({v['status']})" for v in overview["vitals"]) or "none logged"
    mood = overview["checkins"][0]["mood"] if overview["checkins"] else None
    appts = overview["appointments"]
    facts = (
        f"Patient: {name}. Today's medicines — taken {counts['taken']}, missed {counts['missed']}, "
        f"pending {counts['due'] + counts['upcoming']}. 7-day adherence: {adh if adh is not None else 'n/a'}%. "
        f"Latest vitals: {vitals}. Latest mood (1-5): {mood or 'no check-in'}. "
        f"Next appointment: {appts[0]['doctor_name'] + ' on ' + appts[0]['date'] + ' ' + appts[0]['time'] if appts else 'none'}. "
        f"Active SOS alerts: {sum(1 for s in overview['sos'] if s['status'] == 'active')}."
    )
    raw = chat_completion(
        [
            {
                "role": "system",
                "content": (
                    "Write a short daily health update for the family of an elderly patient. "
                    f"{_lang_rule(lang)} Use 3-5 short bullet points, warm tone, and highlight anything that needs attention "
                    "(missed doses, abnormal vitals, low mood, SOS). Do not diagnose. Use only the facts given."
                ),
            },
            {"role": "user", "content": facts},
        ],
        max_tokens=300,
    )
    return raw or f"Daily update — {facts}"
