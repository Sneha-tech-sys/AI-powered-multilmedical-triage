"""Rule-based report explanation in English, Hindi and Hinglish.

Used whenever the LLM is unavailable (no key, no credits, timeout), so a patient always gets a
plain-language explanation built only from values the deterministic lab parser verified.
"""
from __future__ import annotations

import re
from typing import Any

LANGS = ("English", "Hindi", "Hinglish")

# What each test measures, in plain words: (English, Hindi, Hinglish)
MEANING: dict[str, tuple[str, str, str]] = {
    "hemoglobin": ("carries oxygen in your blood; low levels can mean anaemia",
                   "खून में ऑक्सीजन ले जाता है; कम होने पर खून की कमी (एनीमिया) हो सकती है",
                   "khoon mein oxygen le jaata hai; kam ho to khoon ki kami (anaemia) ho sakti hai"),
    "wbc": ("white blood cells that fight infection",
            "सफ़ेद रक्त कोशिकाएँ जो इंफ़ेक्शन से लड़ती हैं",
            "white blood cells jo infection se ladte hain"),
    "platelets": ("help your blood clot; very low levels can cause bleeding",
                  "खून जमने में मदद करते हैं; बहुत कम होने पर ब्लीडिंग हो सकती है",
                  "khoon jamne mein madad karte hain; bahut kam ho to bleeding ho sakti hai"),
    "rbc": ("red blood cells that carry oxygen", "लाल रक्त कोशिकाएँ जो ऑक्सीजन ले जाती हैं",
            "red blood cells jo oxygen le jaate hain"),
    "esr": ("a general marker of inflammation in the body", "शरीर में सूजन (इन्फ़्लेमेशन) का सामान्य संकेत",
            "body mein inflammation (sujan) ka general sign"),
    "glucose_fasting": ("blood sugar after an overnight fast; high levels can point to diabetes",
                        "खाली पेट ब्लड शुगर; ज़्यादा होने पर डायबिटीज़ का संकेत हो सकता है",
                        "khaali pet blood sugar; zyada ho to diabetes ka sign ho sakta hai"),
    "glucose_pp": ("blood sugar about 2 hours after a meal", "खाने के लगभग 2 घंटे बाद ब्लड शुगर",
                   "khaane ke kareeb 2 ghante baad blood sugar"),
    "glucose_random": ("blood sugar at any time of day", "दिन में किसी भी समय का ब्लड शुगर",
                       "din mein kisi bhi time ka blood sugar"),
    "hba1c": ("your average blood sugar over the last 3 months", "पिछले 3 महीनों का औसत ब्लड शुगर",
              "pichhle 3 mahino ka average blood sugar"),
    "cholesterol_total": ("total fat (cholesterol) in your blood", "खून में कुल कोलेस्ट्रॉल (चर्बी)",
                          "khoon mein total cholesterol (fat)"),
    "ldl": ("'bad' cholesterol; high levels raise heart risk", "'खराब' कोलेस्ट्रॉल; ज़्यादा होने पर दिल का खतरा बढ़ता है",
            "'bad' cholesterol; zyada ho to heart ka risk badhta hai"),
    "hdl": ("'good' cholesterol that protects the heart", "'अच्छा' कोलेस्ट्रॉल जो दिल की रक्षा करता है",
            "'good' cholesterol jo heart ko protect karta hai"),
    "triglycerides": ("a type of blood fat linked to diet", "खून की एक तरह की चर्बी जो खान-पान से जुड़ी है",
                      "khoon ki ek tarah ki fat jo diet se judi hai"),
    "creatinine": ("shows how well your kidneys filter waste", "बताता है कि किडनी कितनी अच्छी तरह सफ़ाई कर रही है",
                   "batata hai ki kidney kitni achhi tarah kaam kar rahi hai"),
    "urea": ("a waste product cleared by the kidneys", "एक वेस्ट जिसे किडनी बाहर निकालती है",
             "ek waste jise kidney bahar nikaalti hai"),
    "uric_acid": ("high levels can cause gout (joint pain)", "ज़्यादा होने पर गठिया (जोड़ों का दर्द) हो सकता है",
                  "zyada ho to gout (joints mein dard) ho sakta hai"),
    "sodium": ("a salt that keeps body fluids balanced", "शरीर में पानी का संतुलन रखने वाला नमक",
               "body mein paani ka balance rakhne wala salt"),
    "potassium": ("a mineral that keeps your heart rhythm steady", "दिल की धड़कन को सही रखने वाला मिनरल",
                  "heart ki dhadkan ko sahi rakhne wala mineral"),
    "calcium": ("needed for bones, nerves and muscles", "हड्डियों, नसों और मांसपेशियों के लिए ज़रूरी",
                "haddiyon, nerves aur muscles ke liye zaroori"),
    "tsh": ("controls your thyroid; high often means an underactive thyroid",
            "थायरॉइड को कंट्रोल करता है; ज़्यादा होने पर अक्सर थायरॉइड धीमा होता है",
            "thyroid ko control karta hai; zyada ho to aksar thyroid slow hota hai"),
    "t3": ("a thyroid hormone", "एक थायरॉइड हार्मोन", "ek thyroid hormone"),
    "t4": ("a thyroid hormone", "एक थायरॉइड हार्मोन", "ek thyroid hormone"),
    "vitamin_d": ("needed for strong bones and immunity", "मज़बूत हड्डियों और इम्युनिटी के लिए ज़रूरी",
                  "strong haddiyon aur immunity ke liye zaroori"),
    "vitamin_b12": ("needed for nerves and making blood", "नसों और खून बनने के लिए ज़रूरी",
                    "nerves aur khoon banne ke liye zaroori"),
    "sgpt": ("a liver enzyme; high levels can mean liver stress", "लिवर एंज़ाइम; ज़्यादा होने पर लिवर पर दबाव हो सकता है",
             "liver enzyme; zyada ho to liver par stress ho sakta hai"),
    "sgot": ("a liver and muscle enzyme", "लिवर और मांसपेशियों का एंज़ाइम", "liver aur muscles ka enzyme"),
    "bilirubin_total": ("high levels can cause jaundice (yellow skin/eyes)",
                        "ज़्यादा होने पर पीलिया (आँखें/त्वचा पीली) हो सकता है",
                        "zyada ho to jaundice (aankhein/skin peeli) ho sakta hai"),
    "crp": ("rises with infection or inflammation", "इंफ़ेक्शन या सूजन में बढ़ता है", "infection ya inflammation mein badhta hai"),
}

STATUS = {
    "English": {"normal": "normal", "low": "low", "high": "high",
                "critical_low": "very low (critical)", "critical_high": "very high (critical)"},
    "Hindi": {"normal": "सामान्य", "low": "कम", "high": "ज़्यादा",
              "critical_low": "बहुत कम (गंभीर)", "critical_high": "बहुत ज़्यादा (गंभीर)"},
    "Hinglish": {"normal": "normal", "low": "kam (low)", "high": "zyada (high)",
                 "critical_low": "bahut kam (critical)", "critical_high": "bahut zyada (critical)"},
}

SPECIALIST_HI = {
    "General Physician": "जनरल फ़िज़िशियन", "Cardiologist": "हृदय रोग विशेषज्ञ (कार्डियोलॉजिस्ट)",
    "Endocrinologist": "एंडोक्राइनोलॉजिस्ट (हार्मोन/डायबिटीज़)", "Nephrologist": "किडनी विशेषज्ञ (नेफ्रोलॉजिस्ट)",
    "Gastroenterologist": "पेट/लिवर विशेषज्ञ (गैस्ट्रोएंटेरोलॉजिस्ट)", "Hematologist": "रक्त रोग विशेषज्ञ (हेमेटोलॉजिस्ट)",
    "Orthopedic": "हड्डी रोग विशेषज्ञ (ऑर्थोपेडिक)", "Neurologist": "न्यूरोलॉजिस्ट (नसों के विशेषज्ञ)", "Rheumatologist": "जोड़ों के विशेषज्ञ (रूमेटोलॉजिस्ट)",
}

TEXT = {
    "English": {
        "intro": "Your report has {n} test value(s). {ok} are in the normal range{attn}.",
        "attn": " and {m} need attention",
        "all_ok": "Good news: all values are within the normal range.",
        "needs": "Values to look at:",
        "line": "• {name}: {value} {unit} is {status} (normal: {ref}).\n   What it is: {meaning}.",
        "line_plain": "• {name}: {value} {unit} is {status} (normal: {ref}).",
        "normal_list": "Normal: {names}.",
        "critical": "⚠ Critical value: {names}. Please contact a doctor today.",
        "doctor": "Suggested doctor: {names}.",
        "not_medical": "This file doesn't look like a medical report: no lab tests or medical terms were found. "
                       "Please upload a blood test, scan report or prescription.",
        "no_text": "We saved your report, but couldn't read values from this image without the AI service. "
                   "For an instant explanation, upload the PDF version of the report.",
        "no_values": "We saved your report but couldn't find any lab values we recognise. Please show it to your doctor.",
        "footer": "This is for understanding only, not a diagnosis. Please confirm with your doctor.",
    },
    "Hindi": {
        "intro": "आपकी रिपोर्ट में {n} जाँच वैल्यू हैं। {ok} सामान्य सीमा में हैं{attn}।",
        "attn": " और {m} पर ध्यान देने की ज़रूरत है",
        "all_ok": "अच्छी खबर: सभी वैल्यू सामान्य सीमा में हैं।",
        "needs": "इन वैल्यू पर ध्यान दें:",
        "line": "• {name}: {value} {unit} — {status} है (सामान्य: {ref})।\n   यह क्या है: {meaning}।",
        "line_plain": "• {name}: {value} {unit} — {status} है (सामान्य: {ref})।",
        "normal_list": "सामान्य: {names}।",
        "critical": "⚠ गंभीर वैल्यू: {names}। कृपया आज ही डॉक्टर से संपर्क करें।",
        "doctor": "सुझाए गए डॉक्टर: {names}।",
        "not_medical": "यह फ़ाइल मेडिकल रिपोर्ट नहीं लगती: इसमें कोई लैब टेस्ट या मेडिकल शब्द नहीं मिले। "
                       "कृपया ब्लड टेस्ट, स्कैन रिपोर्ट या पर्चा अपलोड करें।",
        "no_text": "रिपोर्ट सेव हो गई है, लेकिन AI सेवा के बिना इस फ़ोटो से वैल्यू नहीं पढ़ी जा सकीं। "
                   "तुरंत व्याख्या के लिए रिपोर्ट का PDF अपलोड करें।",
        "no_values": "रिपोर्ट सेव हो गई है, लेकिन इसमें पहचानी जाने वाली कोई लैब वैल्यू नहीं मिली। कृपया इसे डॉक्टर को दिखाएं।",
        "footer": "यह जानकारी केवल समझने के लिए है, निदान नहीं। कृपया अपने डॉक्टर से पुष्टि करें।",
    },
    "Hinglish": {
        "intro": "Aapki report mein {n} test values hain. {ok} normal range mein hain{attn}.",
        "attn": " aur {m} par dhyan dena zaroori hai",
        "all_ok": "Achhi khabar: saari values normal range mein hain.",
        "needs": "In values par dhyan dein:",
        "line": "• {name}: {value} {unit} {status} hai (normal: {ref}).\n   Ye kya hai: {meaning}.",
        "line_plain": "• {name}: {value} {unit} {status} hai (normal: {ref}).",
        "normal_list": "Normal: {names}.",
        "critical": "⚠ Critical value: {names}. Kripya aaj hi doctor se contact karein.",
        "doctor": "Suggested doctor: {names}.",
        "not_medical": "Ye file medical report nahi lagti: isme koi lab test ya medical shabd nahi mile. "
                       "Kripya blood test, scan report ya prescription upload karein.",
        "no_text": "Report save ho gayi hai, lekin AI service ke bina is photo se values nahi padh paaye. "
                   "Turant explanation ke liye report ka PDF upload karein.",
        "no_values": "Report save ho gayi hai, lekin isme koi pehchaani jaane wali lab value nahi mili. Kripya doctor ko dikhayein.",
        "footer": "Ye sirf samajhne ke liye hai, diagnosis nahi. Kripya apne doctor se confirm karein.",
    },
}

MEDICAL_WORDS = re.compile(
    r"\b(patient|specimen|sample|reference\s*(range|interval)|haemoglobin|hemoglobin|blood|serum|plasma|urine|"
    r"mg/dl|g/dl|mmol|iu/l|u/l|pathology|laboratory|lab|diagnos\w*|prescription|rx|tablet|tab\.|capsule|dose|"
    r"hospital|clinic|dr\.|doctor|radiology|x-ray|mri|ct\s*scan|ultrasound|impression|findings|discharge)\b",
    re.IGNORECASE,
)


def lang_of(language: str | None) -> str:
    return language if language in LANGS else "English"


def looks_medical(text: str) -> bool:
    """True when extracted text has enough medical vocabulary to be a health document."""
    return len(MEDICAL_WORDS.findall(text or "")) >= 3


def _specialist(name: str, lang: str) -> str:
    return SPECIALIST_HI.get(name, name) if lang == "Hindi" else name


def explain_offline(lab: dict[str, Any] | None, language: str, source_text: str, is_image: bool) -> str:
    """Build a plain-language explanation from verified lab values (no LLM)."""
    lang = lang_of(language)
    t = TEXT[lang]
    values = (lab or {}).get("values") or []
    idx = LANGS.index(lang)

    if not values:
        if is_image and not source_text:
            body = t["no_text"]
        elif source_text and not looks_medical(source_text):
            return t["not_medical"]
        else:
            body = t["no_values"]
        return f"{body}\n\n{t['footer']}"

    abnormal = [v for v in values if v.get("status") != "normal"]
    normal = [v for v in values if v.get("status") == "normal"]
    lines = [
        t["intro"].format(
            n=len(values), ok=len(normal), attn=t["attn"].format(m=len(abnormal)) if abnormal else ""
        )
    ]

    critical = [v["name"] for v in values if str(v.get("status", "")).startswith("critical")]
    if critical:
        lines.append(t["critical"].format(names=", ".join(critical)))

    if abnormal:
        lines.append("")
        lines.append(t["needs"])
        for v in abnormal:
            meaning = MEANING.get(v.get("key", ""), (None, None, None))[idx]
            fields = {
                "name": v.get("name", ""),
                "value": f"{v.get('value'):g}" if isinstance(v.get("value"), (int, float)) else v.get("value"),
                "unit": v.get("unit", ""),
                "status": STATUS[lang].get(v.get("status", ""), v.get("status", "")),
                "ref": v.get("reference", "") or "—",
                "meaning": meaning,
            }
            lines.append((t["line"] if meaning else t["line_plain"]).format(**fields).replace("  ", " "))
    else:
        lines.append(t["all_ok"])

    if normal:
        lines.append("")
        lines.append(t["normal_list"].format(names=", ".join(v.get("name", "") for v in normal)))

    specialists = (lab or {}).get("recommended_specialists") or []
    if abnormal and specialists:
        lines.append(t["doctor"].format(names=", ".join(_specialist(s, lang) for s in specialists)))

    lines.append("")
    lines.append(t["footer"])
    return "\n".join(lines)
