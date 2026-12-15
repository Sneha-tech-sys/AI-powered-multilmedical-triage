"""Plain-language AI explanation of uploaded medical reports (PDF text or image via a vision model).

Falls back to a fixed message when no LLM key is configured, so uploads always succeed.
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
        logger.warning("Report LLM call failed: %s", exc)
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
    """Explain a lab report / prescription in plain language."""
    lang = _lang(language)
    instruction = (
        "You are a kind medical report explainer for patients in India. "
        f"{_lang_rule(lang)} Read this medical document and return ONLY JSON:\n"
        '{"document_type": "lab_report|prescription|discharge_summary|imaging|other", '
        '"summary": "3-6 short, simple sentences anyone can understand", '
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
