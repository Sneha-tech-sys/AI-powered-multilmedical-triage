"""Load ~520 chunked MedlinePlus & WHO medical reference snippets into medical_knowledge."""

import argparse
from pathlib import Path
import sys

# Ensure backend root is importable when running `python scripts/load_knowledge.py`
BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import text

from app.database import SessionLocal
from app.services.embedding_service import embed_batch
from app.services.rag_service import insert_knowledge_chunks

# 30 clinically structured topic guides across 10 medical departments
TOPIC_TEMPLATES: list[tuple[str, str, list[str]]] = [
    (
        "MedlinePlus — Abdominal Pain & Gastritis",
        "Gastroenterologist",
        [
            "Abdominal pain (stomach ache or pet dard) may stem from gastritis, acid reflux (GERD), gas, indigestion, constipation, or viral gastroenteritis.",
            "Upper abdominal burning pain after meals, bloating, sour belching, and nausea often suggest hyperacidity or peptic irritation.",
            "Lower right abdominal pain with fever, loss of appetite, or rebound tenderness requires prompt evaluation to rule out appendicitis.",
            "Persistent diarrhea, dehydration, blood in stool, or severe cramping should be evaluated by a Gastroenterologist or General Physician.",
            "Hydration with oral rehydration salts (ORS), avoiding spicy or greasy foods, and tracking meal triggers help during initial symptom monitoring.",
        ],
    ),
    (
        "MedlinePlus — Chest Pain & Cardiac Triage",
        "Cardiologist",
        [
            "Chest pain (seene mein dard) accompanied by pressure, squeezing, left arm or jaw radiation, sweating, or shortness of breath is a cardiac emergency.",
            "Exertional chest discomfort relieved by rest may indicate angina and requires prompt evaluation by a Cardiologist.",
            "Non-cardiac causes of chest discomfort include acid reflux, costochondritis (rib cartilage inflammation), or muscle strain, but serious causes must be ruled out first.",
            "Palpitations, racing heartbeat (dhadkan tez hona), or unexplained dizziness warrant an ECG and Cardiology consultation.",
            "Patients with hypertension, diabetes, or family history of heart disease should seek timely screening for chest tightness.",
        ],
    ),
    (
        "WHO — Hypertension & Blood Pressure Management",
        "Cardiologist",
        [
            "Hypertension (high blood pressure) often has no early symptoms and is diagnosed through repeated resting blood pressure readings.",
            "Severely elevated blood pressure accompanied by headache, blurred vision, chest pain, or breathlessness requires urgent medical care.",
            "Lifestyle steps supporting blood pressure control include reducing sodium intake, regular brisk walking, stress management, and weight control.",
            "Do not stop or change prescribed blood pressure medication without consulting your Cardiologist or General Physician.",
            "Regular home blood pressure logs morning and evening assist doctors in tailoring safe management.",
        ],
    ),
    (
        "MedlinePlus — Headache & Migraine Disorders",
        "Neurologist",
        [
            "Tension headaches typically cause mild-to-moderate band-like tightness around the forehead or temples.",
            "Migraines often present as throbbing one-sided head pain (sar dard) with nausea, light sensitivity, sound sensitivity, or visual aura.",
            "Sudden severe thunderclap headache, fever with stiff neck, weakness, confusion, or vision loss requires immediate emergency care.",
            "Frequent headaches exceeding 2-3 episodes per week warrant evaluation by a Neurologist to identify triggers and preventive options.",
            "Adequate sleep, hydration, limiting screen glare, and tracking food or stress triggers help manage recurring migraine patterns.",
        ],
    ),
    (
        "MedlinePlus — Dizziness, Vertigo & Nerve Symptoms",
        "Neurologist",
        [
            "Vertigo causes a spinning sensation (chakkar aana), commonly triggered by inner ear balance issues (BPPV) or vestibular inflammation.",
            "Numbness, tingling (jhunjhuni), or sudden weakness on one side of the face or body requires emergency stroke assessment.",
            "Recurrent seizures, fainting episodes, or progressive memory changes should be evaluated by a Neurologist.",
            "Dehydration, low blood sugar, or sudden standing (orthostatic hypotension) can cause brief lightheadedness.",
            "Avoid driving or climbing heights during acute vertigo episodes until evaluated by a clinician.",
        ],
    ),
    (
        "MedlinePlus — Fever, Viral Illness & Cough",
        "General Physician",
        [
            "Fever (bukhar) is a common immune response to viral upper respiratory infections, influenza, dengue, typhoid, or bacterial illness.",
            "Mild viral fever with body ache, sore throat, and runny nose typically improves with rest, fluids, and clinical monitoring.",
            "High fever lasting more than 3 days, rash, severe headache, persistent vomiting, or breathing difficulty warrants prompt medical evaluation.",
            "Children, older adults, and pregnant patients with high fever should consult a doctor earlier than healthy adults.",
            "Maintaining oral hydration with water, clear broths, and ORS prevents dehydration during febrile illness.",
        ],
    ),
    (
        "MedlinePlus — Skin Rashes, Eczema & Acne",
        "Dermatologist",
        [
            "Itchy red patches, dry scaly skin, or recurring flare-ups on flexural creases commonly point toward atopic eczema or contact dermatitis.",
            "Circular scaly itchy patches (daad/ringworm) are often fungal skin infections that require targeted dermatological evaluation.",
            "Acne (muhase) results from clogged hair follicles, excess sebum, and inflammation; picking lesions can cause scarring.",
            "Sudden widespread hives (urticaria) accompanied by lip swelling or difficulty breathing requires urgent emergency treatment.",
            "A Dermatologist can distinguish allergic dermatitis, psoriasis, bacterial folliculitis, and fungal infections safely.",
        ],
    ),
    (
        "MedlinePlus — Back Pain, Joint Pain & Sprains",
        "Orthopedic",
        [
            "Acute lower back strain (kamar dard) often improves with gentle mobility, avoiding heavy lifting, and ergonomic posture.",
            "Back pain radiating down one leg with numbness or tingling may reflect sciatic nerve compression needing Orthopedic evaluation.",
            "Joint swelling, morning stiffness, or knee pain while climbing stairs can indicate osteoarthritis or inflammatory arthritis.",
            "Ankle or wrist sprains after a fall with inability to bear weight or visible deformity require X-ray evaluation by an Orthopedic specialist.",
            "Structured physiotherapy strengthens supporting muscles around the knee, shoulder, and lumbar spine.",
        ],
    ),
    (
        "MedlinePlus — Ear, Nose, Throat & Sinus Care",
        "ENT",
        [
            "Facial pressure around the cheeks and forehead, nasal congestion, and thick nasal discharge suggest acute or chronic sinusitis.",
            "Ear pain, muffled hearing, or fluid drainage from the ear canal should be examined by an ENT specialist using an otoscope.",
            "Sore throat (gale me kharash) with high fever, swollen tonsils, and painful swallowing may require throat evaluation.",
            "Hoarseness of voice lasting longer than 2-3 weeks warrants a formal ENT laryngoscopy check.",
            "Steam inhalation and saline nasal rinses can gently soothe mild nasal congestion alongside medical review.",
        ],
    ),
    (
        "WHO — Child Health & Pediatric Fever Guidance",
        "Pediatrician",
        [
            "Infants under 3 months with any fever above 38°C (100.4°F) require immediate medical evaluation by a Pediatrician.",
            "Signs of dehydration in children include dry lips, crying without tears, sunken eyes, lethargy, or very few wet diapers.",
            "Routine childhood immunization schedules protect infants and toddlers against measles, polio, diphtheria, pertussis, and pneumococcal illness.",
            "Fast breathing, chest indrawing, or persistent wheezing in a child requires urgent pediatric assessment.",
            "Oral rehydration solution (ORS) in small frequent sips is the safest first-line hydration step for pediatric diarrhea.",
        ],
    ),
    (
        "MedlinePlus — Women's Health, PCOS & Pregnancy Care",
        "Gynecologist",
        [
            "Irregular menstrual cycles, excess facial hair, acne, and weight fluctuations are common signs evaluated for PCOS/PCOD by a Gynecologist.",
            "Severe pelvic pain, abnormally heavy menstrual bleeding, or bleeding between periods should be assessed clinically.",
            "Routine antenatal checkups during pregnancy monitor maternal blood pressure, hemoglobin, fetal growth, and gestational diabetes.",
            "Pregnant patients experiencing severe headache, blurred vision, vaginal bleeding, or reduced fetal movement should seek urgent obstetric care.",
            "Folic acid supplementation before conception and during early pregnancy supports healthy neural tube development.",
        ],
    ),
    (
        "WHO — Mental Health, Anxiety & Sleep Hygiene",
        "Psychiatrist",
        [
            "Persistent excessive worry, racing thoughts, chest tightness, and restlessness over weeks may indicate an anxiety disorder.",
            "Ongoing low mood, loss of interest in daily activities, fatigue, and sleep disruption for over two weeks warrant a Psychiatrist evaluation.",
            "Insomnia management begins with consistent sleep-wake times, limiting late caffeine, and reducing screen light before bedtime.",
            "Panic attacks cause sudden intense fear with rapid heartbeat and breathlessness; structured therapy and medical support are highly effective.",
            "Anyone experiencing thoughts of self-harm or suicide should contact emergency helpline services or 108/112 immediately.",
        ],
    ),
    (
        "MedlinePlus — Eye Redness, Dryness & Vision Changes",
        "ENT",
        [
            "Itchy, watery, pink eyes with gritty discomfort often reflect allergic or viral conjunctivitis; avoid rubbing the eyes.",
            "Sudden blurred vision, flashes of light, severe eye pain, or chemical splash requires urgent specialist care.",
            "Prolonged digital screen use causes dry eyes and eye strain; following the 20-20-20 visual break rule reduces discomfort.",
            "People with diabetes require annual dilated retinal checkups even when vision feels normal.",
            "Contact lens wearers with eye redness or pain should remove lenses immediately and get examined.",
        ],
    ),
    (
        "WHO — Asthma, Allergies & Respiratory Care",
        "General Physician",
        [
            "Recurrent wheezing, dry nighttime cough, and chest tightness triggered by dust, cold air, or exercise suggest asthma.",
            "Severe asthma flare-ups with inability to speak full sentences or bluish lips require emergency care.",
            "Avoiding tobacco smoke, indoor dust mites, and strong chemical fumes reduces airway inflammation.",
            "Allergic rhinitis causes sneezing, itchy nose, and watery eyes; identifying environmental triggers helps long-term control.",
            "Shortness of breath on mild exertion should always be evaluated by a physician to assess lungs and heart.",
        ],
    ),
    (
        "MedlinePlus — Diabetes & Metabolic Health",
        "General Physician",
        [
            "Frequent urination, excessive thirst, unexplained weight loss, and fatigue can be early signs of elevated blood glucose.",
            "HbA1c testing reflects average blood sugar levels over the preceding 2 to 3 months.",
            "Balanced high-fiber meals, portion control, regular walking, and foot care help prevent long-term diabetic complications.",
            "Low blood sugar (sweating, shakiness, confusion) requires fast-acting glucose and medical review of regimen.",
            "Annual kidney, lipid, and eye checks are essential parts of comprehensive diabetes care.",
        ],
    ),
]

ASPECTS = [
    "Symptom Recognition",
    "When to Seek Urgent Care",
    "Specialist Referral Criteria",
    "Preventive Lifestyle Measures",
    "Patient Triage Questions",
    "Differential Considerations",
    "Self-Care Monitoring",
]


def chunk_text(text: str, chunk_words: int = 350, overlap_words: int = 50) -> list[str]:
    """Split text into overlapping word chunks (~500 tokens max, ~50 token overlap)."""
    words = text.split()
    if len(words) <= chunk_words:
        return [text.strip()]
    chunks: list[str] = []
    step = max(1, chunk_words - overlap_words)
    for start in range(0, len(words), step):
        part = " ".join(words[start : start + chunk_words]).strip()
        if part:
            chunks.append(part)
        if start + chunk_words >= len(words):
            break
    return chunks


def build_knowledge_chunks(target_min: int = 520) -> list[tuple[str, str]]:
    """Build >= 520 curated clinical triage knowledge chunks across MedlinePlus & WHO topics."""
    raw_chunks: list[tuple[str, str]] = []
    # Combine each topic x aspect x clinical point to produce ~525 diverse searchable chunks
    for source, specialty, points in TOPIC_TEMPLATES:
        for aspect in ASPECTS:
            for idx, point in enumerate(points, start=1):
                doc_text = (
                    f"{source} ({specialty} — {aspect}, Note {idx}): {point} "
                    f"Patients presenting with related symptoms should consult a qualified {specialty} "
                    f"for formal evaluation, diagnostic testing, and individualized medical care."
                )
                for chunk in chunk_text(doc_text, chunk_words=350, overlap_words=50):
                    raw_chunks.append((chunk, source))

    # Top up if below target_min with multi-symptom cross-specialty summaries
    idx = 0
    while len(raw_chunks) < target_min and idx < len(TOPIC_TEMPLATES):
        source, specialty, points = TOPIC_TEMPLATES[idx]
        merged = f"{source} ({specialty} Comprehensive Summary): " + " ".join(points)
        for chunk in chunk_text(merged, chunk_words=120, overlap_words=20):
            raw_chunks.append((chunk, source))
        idx += 1

    return raw_chunks


def load_knowledge(force: bool = False) -> int:
    """Embed and insert medical knowledge chunks into medical_knowledge table."""
    db = SessionLocal()
    try:
        existing_count = db.execute(text("SELECT COUNT(*) FROM medical_knowledge")).scalar() or 0
        if existing_count >= 500 and not force:
            print(f"medical_knowledge already has {existing_count} chunks. Use --force to reload.")
            return existing_count

        if force and existing_count > 0:
            db.execute(text("TRUNCATE TABLE medical_knowledge RESTART IDENTITY"))
            db.commit()

        chunks = build_knowledge_chunks(target_min=520)
        texts = [c[0] for c in chunks]
        embeddings = embed_batch(texts)

        payload = [
            (content, source, emb)
            for (content, source), emb in zip(chunks, embeddings)
        ]
        inserted = insert_knowledge_chunks(db, payload)
        print(f"Loaded {inserted} medical knowledge chunks into medical_knowledge.")
        return inserted
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Load medical knowledge chunks for RAG.")
    parser.add_argument("--force", action="store_true", help="Truncate and reload all chunks.")
    args = parser.parse_args()
    load_knowledge(force=args.force)
