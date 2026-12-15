import pytest

from app.services.lab_report_service import analyze_lab_report
from app.services.report_explainer import explain_offline, looks_medical

LAB_TEXT = """City Pathology Laboratory
Patient: Test Patient   Sample: Blood (serum)
Test                 Result   Unit    Reference Range
Hemoglobin           9.1      g/dL    12.0 - 15.0
Fasting Blood Sugar  92       mg/dL   70 - 100
Potassium            6.9      mEq/L   3.5 - 5.1
TSH                  2.1      uIU/mL  0.4 - 4.0
"""

RESUME_TEXT = """Jane Doe - Software Engineer
Experience: Built React and FastAPI applications. Skills: Python, SQL, Docker.
Education: B.Tech Computer Science. Projects: portfolio website, chat app."""


def _lab():
    return analyze_lab_report(LAB_TEXT, []).to_dict()


def test_lab_text_is_medical_and_resume_is_not():
    assert looks_medical(LAB_TEXT)
    assert not looks_medical(RESUME_TEXT)


def test_english_explanation_lists_abnormal_values_and_meaning():
    text = explain_offline(_lab(), "English", LAB_TEXT, False)
    assert "Hemoglobin" in text and "low" in text
    assert "anaemia" in text  # plain-language meaning of the test
    assert "Critical value" in text and "Potassium" in text
    assert "not a diagnosis" in text


def test_hindi_and_hinglish_explanations():
    hindi = explain_offline(_lab(), "Hindi", LAB_TEXT, False)
    assert "कम" in hindi and "निदान नहीं" in hindi
    hinglish = explain_offline(_lab(), "Hinglish", LAB_TEXT, False)
    assert "kam (low)" in hinglish and "doctor" in hinglish


def test_non_medical_document_gets_clear_message():
    for lang, phrase in [("English", "doesn't look like a medical report"), ("Hindi", "मेडिकल रिपोर्ट नहीं"),
                         ("Hinglish", "medical report nahi")]:
        assert phrase in explain_offline(None, lang, RESUME_TEXT, False)


def test_image_without_ai_asks_for_pdf():
    assert "PDF" in explain_offline(None, "English", "", True)


@pytest.mark.asyncio
async def test_re_explain_requires_auth(client):
    resp = await client.post("/api/reports/1/explain", json={"language": "Hindi"})
    assert resp.status_code == 401
