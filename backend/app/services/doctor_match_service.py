from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.models.doctor import Doctor

CANONICAL_SPECIALTIES: list[str] = [
    "Cardiologist",
    "Dermatologist",
    "Neurologist",
    "General Physician",
    "Orthopedic",
    "ENT",
    "Gastroenterologist",
    "Pediatrician",
    "Gynecologist",
    "Psychiatrist",
]

SPECIALTY_KEYWORDS: dict[str, list[str]] = {
    "Cardiologist": [
        "chest", "heart", "palpitation", "blood pressure", "bp", "hypertension",
        "cardiac", "angina", "pulse", "shortness of breath",
        "सीने", "दिल", "हृदय", "धड़कन", "ब्लड प्रेशर", "छाती",
        "seene", "dil", "chhati", "dhadkan", "heart pain",
    ],
    "Dermatologist": [
        "skin", "rash", "itch", "itching", "acne", "pimple", "eczema",
        "hair fall", "dandruff", "allergy", "hives", "fungal", "psoriasis",
        "त्वचा", "खुजली", "दाने", "मुंहासे", "बाल झड़ना", "एलर्जी",
        "khujli", "daane", "twacha", "chamdi", "muhase", "baal jhadna",
    ],
    "Neurologist": [
        "headache", "migraine", "dizzy", "dizziness", "vertigo", "seizure",
        "numbness", "tingling", "memory", "tremor", "stroke", "nerve", "head",
        "सिरदर्द", "चक्कर", "माइग्रेन", "सुन्न", "सिर", "दिमाग", "झुनझुनी",
        "sar dard", "sir dard", "chakkar", "sunn", "jhunjhuni", "dimag",
    ],
    "Orthopedic": [
        "bone", "joint", "knee", "back", "spine", "shoulder", "arm", "leg",
        "fracture", "sprain", "arthritis", "muscle", "neck pain", "ankle", "wrist",
        "हड्डी", "जोड़", "घुटना", "कमर", "पीठ", "हाथ", "पैर", "कंधा", "मोच",
        "haddi", "jod", "ghutna", "ghutne", "ghutno", "kamar", "peeth", "haath", "pair", "kandha", "moch",
    ],
    "ENT": [
        "ear", "nose", "throat", "tonsil", "sinus", "hearing", "voice",
        "hoarse", "swallow", "sore throat", "eye", "eyes", "vision",
        "कान", "नाक", "गला", "टॉन्सिल", "साइनस", "आवाज़", "आंख", "आँख",
        "kaan", "naak", "gala", "kharash", "aankh", "aankhon",
    ],
    "Gastroenterologist": [
        "stomach", "abdomen", "belly", "acidity", "gas", "constipation",
        "diarrhea", "vomit", "vomiting", "nausea", "liver", "ulcer", "digestion",
        "पेट", "एसिडिटी", "गैस", "कब्ज", "दस्त", "उल्टी", "पाचन",
        "pet", "pait", "qabz", "kabz", "ulti", "dast", "gas",
    ],
    "Pediatrician": [
        "child", "baby", "infant", "kid", "toddler", "newborn", "vaccination",
        "बच्चा", "बच्चे", "शिशु",
        "baccha", "bacha", "bachche", "bacche", "bachcha", "bachon", "shishu",
    ],
    "Gynecologist": [
        "period", "menstrual", "pregnancy", "pregnant", "pcos", "pcod",
        "pelvic", "uterus", "ovary", "irregular periods", "cramps",
        "माहवारी", "पीरियड्स", "गर्भावस्था", "प्रेग्नेंसी",
        "mahawari", "pregnancy", "garbhavastha",
    ],
    "Psychiatrist": [
        "anxiety", "depression", "stress", "panic", "insomnia", "sleep",
        "mental", "sad", "mood", "overthinking", "fear",
        "तनाव", "चिंता", "डिप्रेशन", "नींद", "घबराहट", "उदासी",
        "tanav", "chinta", "neend", "ghabrahat", "udaasi",
        "suicidal", "suicide", "self harm", "want to die", "don't want to live", "do not want to live",
        "marna chahta", "marna chahti", "jeena nahi",
    ],
    "General Physician": [
        "fever", "cold", "cough", "flu", "weakness", "fatigue", "tired",
        "infection", "body ache", "viral", "checkup", "chills",
        "बुखार", "जुकाम", "खांसी", "कमजोरी", "थकान", "सर्दी",
        "bukhar", "zukam", "khansi", "kamzori", "thakan", "sardi",
    ],
}

LOCATION_ONLY_KEYWORDS: frozenset[str] = frozenset(
    {"arm", "leg", "haath", "pair", "हाथ", "पैर", "head", "सिर", "eye", "eyes"}
)

HIGH_URGENCY_KEYWORDS: list[str] = [
    "chest pain", "pain in my chest", "severe chest", "can't breathe",
    "cannot breathe", "difficulty breathing", "shortness of breath",
    "unconscious", "fainted", "heavy bleeding", "stroke", "paralysis",
    "suicidal", "suicide", "heart attack", "seizure",
    "सीने में तेज दर्द", "सांस नहीं आ रही", "बेहोश", "दिल का दौरा",
    "seene mein tez dard", "saans nahi", "behosh", "heart attack",
]


def has_clear_symptom_signal(text: str) -> bool:
    """Return True if the text contains at least one recognizable clinical/symptom keyword."""
    normalized = (text or "").lower()
    if any(keyword in normalized for keyword in HIGH_URGENCY_KEYWORDS):
        return True
    return any(
        kw in normalized
        for keywords in SPECIALTY_KEYWORDS.values()
        for kw in keywords
    )


def match_specialties_from_text(text: str) -> list[str]:
    """Match English, Hindi, and Hinglish symptom keywords to canonical specialties."""
    normalized = text.lower()
    scores: list[tuple[int, str]] = []

    for specialty, keywords in SPECIALTY_KEYWORDS.items():
        # Body-location words ("arm", "leg") say where, not what: "rash on my arms" is a skin problem.
        hits = sum(0.5 if kw in LOCATION_ONLY_KEYWORDS else 1.0 for kw in keywords if kw in normalized)
        if hits > 0:
            scores.append((hits, specialty))

    if not scores:
        return ["General Physician"]

    scores.sort(key=lambda item: item[0], reverse=True)
    top_score = scores[0][0]
    # Drop a runner-up that only matched on a body location when a real symptom matched elsewhere.
    ranked = [specialty for score, specialty in scores if score >= 1 or top_score < 1]
    # A child's symptoms go to a pediatrician first, whatever organ is involved.
    if "Pediatrician" in ranked:
        ranked.remove("Pediatrician")
        ranked.insert(0, "Pediatrician")
    return ranked[:2]


def detect_urgency_from_text(text: str) -> str:
    """Detect emergency red-flag phrases in user text."""
    normalized = text.lower()
    if any(keyword in normalized for keyword in HIGH_URGENCY_KEYWORDS):
        return "high"
    if any(w in normalized for w in ["severe", "intense", "high fever", "tez", "तेज", "बहुत दर्द"]):
        return "medium"
    return "low"


def find_matching_doctors(db: Session, specialties: list[str], limit: int = 5) -> list[Doctor]:
    """Query top-rated doctors matching suggested specialties."""
    valid_specialties = [s for s in specialties if s in CANONICAL_SPECIALTIES]
    if not valid_specialties:
        valid_specialties = ["General Physician"]

    doctors = (
        db.query(Doctor)
        .filter(Doctor.specialty.in_(valid_specialties))
        .order_by(desc(Doctor.rating), desc(Doctor.experience_years))
        .limit(limit)
        .all()
    )

    if len(doctors) < limit:
        existing_ids = [d.id for d in doctors]
        fallback_query = db.query(Doctor).filter(Doctor.specialty == "General Physician")
        if existing_ids:
            fallback_query = fallback_query.filter(Doctor.id.notin_(existing_ids))
        extra = fallback_query.order_by(desc(Doctor.rating)).limit(limit - len(doctors)).all()
        doctors.extend(extra)

    return doctors
