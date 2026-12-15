"""Seed 20 doctors across all 10 specialties and 14 days of appointment slots."""

from datetime import date, timedelta
from urllib.parse import quote

from app.database import SessionLocal
from app.models.doctor import AppointmentSlot, Doctor
from app.models.user import User
from app.utils.security import hash_password


def _avatar_data_uri(initials: str, bg: str = "#CCFBF1", fg: str = "#0F766E") -> str:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
        f'<rect width="120" height="120" rx="16" fill="{bg}"/>'
        f'<circle cx="60" cy="44" r="21" fill="{fg}"/>'
        f'<path d="M24 108c0-20 16-34 36-34s36 14 36 34" fill="{fg}"/>'
        f'<text x="60" y="50" text-anchor="middle" fill="#FFFFFF" '
        f'font-family="Inter,Arial,sans-serif" font-size="16" font-weight="700">{initials}</text>'
        f'</svg>'
    )
    return f"data:image/svg+xml;utf8,{quote(svg)}"


DOCTORS_SEED = [
    {
        "name": "Dr. Aarav Sharma",
        "specialty": "Cardiologist",
        "qualification": "MD, DM (Cardiology), FACC",
        "experience_years": 16,
        "bio": "Senior Interventional Cardiologist specializing in preventive cardiology, hypertension management, and chest pain evaluation.",
        "initials": "AS",
        "fee": 1200,
        "hospital": "MediCare Heart & Vascular Institute",
        "languages": ["English", "Hindi"],
        "rating": 4.9,
        "available_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Rajesh K.", "rating": 5.0, "comment": "Very thorough and calm explanation of ECG results.", "date": "2026-11-18"},
            {"patient_name": "Meera V.", "rating": 4.8, "comment": "Took time to answer all lifestyle questions.", "date": "2026-11-02"},
        ],
    },
    {
        "name": "Dr. Priya Nair",
        "specialty": "Cardiologist",
        "qualification": "MD, DM (Cardiology)",
        "experience_years": 12,
        "bio": "Consultant Cardiologist focused on arrhythmias, women's heart health, and non-invasive cardiac diagnostics.",
        "initials": "PN",
        "fee": 1000,
        "hospital": "Sunrise City Medical Centre",
        "languages": ["English", "Malayalam", "Hindi"],
        "rating": 4.8,
        "available_days": ["Mon", "Wed", "Thu", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Suresh M.", "rating": 4.9, "comment": "Clear treatment plan and minimal wait time.", "date": "2026-11-25"},
        ],
    },
    {
        "name": "Dr. Kavita Deshmukh",
        "specialty": "Dermatologist",
        "qualification": "MD (Dermatology, Venereology & Leprology)",
        "experience_years": 11,
        "bio": "Clinical Dermatologist treating eczema, psoriasis, acne, hair disorders, and allergic skin reactions.",
        "initials": "KD",
        "fee": 800,
        "hospital": "MediCare Skin & Wellness Clinic",
        "languages": ["English", "Hindi", "Marathi"],
        "rating": 4.8,
        "available_days": ["Mon", "Tue", "Wed", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Ananya R.", "rating": 5.0, "comment": "Cleared my chronic skin rash within two weeks.", "date": "2026-11-14"},
        ],
    },
    {
        "name": "Dr. Rohan Kapoor",
        "specialty": "Dermatologist",
        "qualification": "MBBS, DDVL, MD",
        "experience_years": 9,
        "bio": "Board-certified dermatologist experienced in pediatric dermatology, fungal infections, and pigmentation care.",
        "initials": "RK",
        "fee": 700,
        "hospital": "Metro Multispeciality Hospital",
        "languages": ["English", "Hindi", "Punjabi"],
        "rating": 4.6,
        "available_days": ["Tue", "Thu", "Fri", "Sat", "Sun"],
        "reviews": [
            {"patient_name": "Vikas T.", "rating": 4.7, "comment": "Practical prescription without unnecessary products.", "date": "2026-10-29"},
        ],
    },
    {
        "name": "Dr. Vikramaditya Sen",
        "specialty": "Neurologist",
        "qualification": "MD, DM (Neurology)",
        "experience_years": 18,
        "bio": "Specialist in migraine disorders, epilepsy, peripheral neuropathy, and stroke rehabilitation.",
        "initials": "VS",
        "fee": 1400,
        "hospital": "MediCare Neurosciences Centre",
        "languages": ["English", "Hindi", "Bengali"],
        "rating": 4.9,
        "available_days": ["Mon", "Tue", "Thu", "Fri"],
        "reviews": [
            {"patient_name": "Deepak S.", "rating": 5.0, "comment": "Finally found relief from chronic migraines.", "date": "2026-11-20"},
        ],
    },
    {
        "name": "Dr. Sunita Krishnan",
        "specialty": "Neurologist",
        "qualification": "MBBS, MD, DM (Neurology)",
        "experience_years": 13,
        "bio": "Neurologist focusing on vertigo, chronic headaches, movement disorders, and nerve conduction studies.",
        "initials": "SK",
        "fee": 1150,
        "hospital": "St. Jude Clinical Hospital",
        "languages": ["English", "Tamil", "Hindi"],
        "rating": 4.7,
        "available_days": ["Mon", "Wed", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Lakshmi N.", "rating": 4.8, "comment": "Explained vertigo triggers clearly and patiently.", "date": "2026-11-10"},
        ],
    },
    {
        "name": "Dr. Rajeshwar Gupta",
        "specialty": "General Physician",
        "qualification": "MBBS, MD (Internal Medicine)",
        "experience_years": 15,
        "bio": "Internal Medicine physician managing acute fevers, respiratory infections, diabetes, and preventive health checkups.",
        "initials": "RG",
        "fee": 500,
        "hospital": "MediCare Central Hospital",
        "languages": ["English", "Hindi"],
        "rating": 4.8,
        "available_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "reviews": [
            {"patient_name": "Neha P.", "rating": 4.9, "comment": "Prompt diagnosis and very approachable.", "date": "2026-11-28"},
        ],
    },
    {
        "name": "Dr. Farhan Siddiqui",
        "specialty": "General Physician",
        "qualification": "MBBS, DNB (Family Medicine)",
        "experience_years": 10,
        "bio": "Primary care physician focused on viral illnesses, metabolic health, thyroid care, and holistic family medicine.",
        "initials": "FS",
        "fee": 550,
        "hospital": "City Care Polyclinic",
        "languages": ["English", "Hindi", "Urdu"],
        "rating": 4.7,
        "available_days": ["Mon", "Tue", "Wed", "Thu", "Sat"],
        "reviews": [
            {"patient_name": "Imran A.", "rating": 4.7, "comment": "Listens carefully and follows up well.", "date": "2026-11-05"},
        ],
    },
    {
        "name": "Dr. Arjun Malhotra",
        "specialty": "Orthopedic",
        "qualification": "MS (Orthopedics), Fellowship in Joint Replacement",
        "experience_years": 14,
        "bio": "Orthopedic surgeon specializing in knee and back pain, sports injuries, fracture care, and spine alignment.",
        "initials": "AM",
        "fee": 950,
        "hospital": "MediCare Bone & Joint Institute",
        "languages": ["English", "Hindi", "Punjabi"],
        "rating": 4.8,
        "available_days": ["Mon", "Tue", "Thu", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Harpreet S.", "rating": 4.9, "comment": "Physiotherapy + medication plan fixed my shoulder pain.", "date": "2026-11-19"},
        ],
    },
    {
        "name": "Dr. Snehal Kulkarni",
        "specialty": "Orthopedic",
        "qualification": "MBBS, DNB (Orthopedics)",
        "experience_years": 11,
        "bio": "Sports injury and musculoskeletal specialist focusing on conservative arthritis and ligament rehabilitation.",
        "initials": "SK",
        "fee": 850,
        "hospital": "Sahyadri Medical Centre",
        "languages": ["English", "Hindi", "Marathi"],
        "rating": 4.6,
        "available_days": ["Tue", "Wed", "Thu", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Pratik D.", "rating": 4.6, "comment": "Very clear guidance on recovery exercises.", "date": "2026-10-22"},
        ],
    },
    {
        "name": "Dr. Meenakshi Iyer",
        "specialty": "ENT",
        "qualification": "MBBS, MS (ENT)",
        "experience_years": 13,
        "bio": "Ear, Nose & Throat specialist treating sinusitis, tonsillitis, throat infections, and hearing issues.",
        "initials": "MI",
        "fee": 750,
        "hospital": "MediCare ENT & Head-Neck Centre",
        "languages": ["English", "Hindi", "Tamil"],
        "rating": 4.8,
        "available_days": ["Mon", "Wed", "Thu", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Karthik R.", "rating": 4.9, "comment": "Gentle examination and effective sinus treatment.", "date": "2026-11-21"},
        ],
    },
    {
        "name": "Dr. Siddharth Bose",
        "specialty": "ENT",
        "qualification": "MBBS, DLO, MS (ENT)",
        "experience_years": 9,
        "bio": "ENT consultant experienced in allergic rhinitis, voice disorders, sleep apnea, and ear infections.",
        "initials": "SB",
        "fee": 650,
        "hospital": "Eastside General Hospital",
        "languages": ["English", "Hindi", "Bengali"],
        "rating": 4.5,
        "available_days": ["Mon", "Tue", "Thu", "Sat", "Sun"],
        "reviews": [
            {"patient_name": "Ritu G.", "rating": 4.5, "comment": "Helpful consultation for recurring sore throat.", "date": "2026-11-01"},
        ],
    },
    {
        "name": "Dr. Sameer Joshi",
        "specialty": "Gastroenterologist",
        "qualification": "MD, DM (Gastroenterology)",
        "experience_years": 15,
        "bio": "Gastroenterologist and hepatologist managing acid reflux, IBS, ulcers, liver disorders, and abdominal pain.",
        "initials": "SJ",
        "fee": 1100,
        "hospital": "MediCare Digestive Health Wing",
        "languages": ["English", "Hindi", "Gujarati"],
        "rating": 4.9,
        "available_days": ["Mon", "Tue", "Wed", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Nikhil B.", "rating": 5.0, "comment": "Accurate diagnosis and practical diet advice.", "date": "2026-11-27"},
        ],
    },
    {
        "name": "Dr. Nandini Rao",
        "specialty": "Gastroenterologist",
        "qualification": "MBBS, MD, DNB (Gastroenterology)",
        "experience_years": 11,
        "bio": "Digestive disease specialist treating gastritis, celiac disease, fatty liver, and chronic digestive discomfort.",
        "initials": "NR",
        "fee": 950,
        "hospital": "Metro Multispeciality Hospital",
        "languages": ["English", "Hindi", "Telugu"],
        "rating": 4.7,
        "available_days": ["Tue", "Wed", "Thu", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Shruti K.", "rating": 4.8, "comment": "Very reassuring and attentive.", "date": "2026-11-12"},
        ],
    },
    {
        "name": "Dr. Anjali Verma",
        "specialty": "Pediatrician",
        "qualification": "MBBS, MD (Pediatrics)",
        "experience_years": 14,
        "bio": "Senior Pediatrician providing newborn care, childhood immunizations, nutrition guidance, and pediatric fever care.",
        "initials": "AV",
        "fee": 700,
        "hospital": "MediCare Mother & Child Care",
        "languages": ["English", "Hindi"],
        "rating": 4.9,
        "available_days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Pooja M.", "rating": 5.0, "comment": "Wonderful with kids and explains everything to parents.", "date": "2026-11-29"},
        ],
    },
    {
        "name": "Dr. Vivek Menon",
        "specialty": "Pediatrician",
        "qualification": "MBBS, DCH, DNB (Pediatrics)",
        "experience_years": 8,
        "bio": "Pediatric specialist focused on respiratory allergies, growth monitoring, and adolescent wellness.",
        "initials": "VM",
        "fee": 600,
        "hospital": "City Care Polyclinic",
        "languages": ["English", "Hindi", "Malayalam"],
        "rating": 4.6,
        "available_days": ["Mon", "Wed", "Thu", "Fri", "Sun"],
        "reviews": [
            {"patient_name": "Arun J.", "rating": 4.7, "comment": "Very patient and thorough checkup.", "date": "2026-11-09"},
        ],
    },
    {
        "name": "Dr. Shalini Chawla",
        "specialty": "Gynecologist",
        "qualification": "MBBS, MS (Obstetrics & Gynecology)",
        "experience_years": 17,
        "bio": "Obstetrician & Gynecologist specializing in prenatal care, PCOS management, and women's preventive health.",
        "initials": "SC",
        "fee": 1000,
        "hospital": "MediCare Women's Wellness Centre",
        "languages": ["English", "Hindi", "Punjabi"],
        "rating": 4.9,
        "available_days": ["Mon", "Tue", "Wed", "Thu", "Sat"],
        "reviews": [
            {"patient_name": "Divya S.", "rating": 5.0, "comment": "Empathetic, respectful, and deeply knowledgeable.", "date": "2026-11-24"},
        ],
    },
    {
        "name": "Dr. Pallavi Banerjee",
        "specialty": "Gynecologist",
        "qualification": "MBBS, DGO, MD (OB-GYN)",
        "experience_years": 10,
        "bio": "Consultant Gynecologist focusing on menstrual disorders, hormonal health, and minimally invasive care.",
        "initials": "PB",
        "fee": 850,
        "hospital": "St. Jude Clinical Hospital",
        "languages": ["English", "Hindi", "Bengali"],
        "rating": 4.7,
        "available_days": ["Tue", "Wed", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Swati L.", "rating": 4.8, "comment": "Very comfortable environment and clear advice.", "date": "2026-11-15"},
        ],
    },
    {
        "name": "Dr. Devendra Hegde",
        "specialty": "Psychiatrist",
        "qualification": "MBBS, MD (Psychiatry)",
        "experience_years": 14,
        "bio": "Consultant Psychiatrist helping patients with anxiety, depression, sleep disorders, and stress management.",
        "initials": "DH",
        "fee": 1200,
        "hospital": "MediCare Behavioral Health Centre",
        "languages": ["English", "Hindi", "Kannada"],
        "rating": 4.8,
        "available_days": ["Mon", "Tue", "Thu", "Fri", "Sat"],
        "reviews": [
            {"patient_name": "Raghav P.", "rating": 4.9, "comment": "Non-judgmental, thoughtful, and evidence-based care.", "date": "2026-11-22"},
        ],
    },
    {
        "name": "Dr. Ayesha Qureshi",
        "specialty": "Psychiatrist",
        "qualification": "MBBS, DPM, DNB (Psychiatry)",
        "experience_years": 9,
        "bio": "Mental health specialist focusing on panic disorders, insomnia, burnout recovery, and cognitive support.",
        "initials": "AQ",
        "fee": 1000,
        "hospital": "Sunrise City Medical Centre",
        "languages": ["English", "Hindi", "Urdu"],
        "rating": 4.7,
        "available_days": ["Mon", "Wed", "Thu", "Fri"],
        "reviews": [
            {"patient_name": "Sana M.", "rating": 4.8, "comment": "Helped me regain healthy sleep patterns.", "date": "2026-11-11"},
        ],
    },
]

DAILY_SLOTS = [
    ("09:00", "09:30"),
    ("09:30", "10:00"),
    ("10:00", "10:30"),
    ("10:30", "11:00"),
    ("11:30", "12:00"),
    ("14:00", "14:30"),
    ("15:00", "15:30"),
    ("16:30", "17:00"),
    ("17:30", "18:00"),
]


DOCTOR_PORTRAITS: list[str] = [
    "/images/doctors/doc-1.jpg",   # Dr. Aarav Sharma (M)
    "/images/doctors/doc-2.jpg",   # Dr. Priya Nair (F)
    "/images/doctors/doc-3.jpg",   # Dr. Kavita Deshmukh (F)
    "/images/doctors/doc-4.jpg",   # Dr. Rohan Kapoor (M)
    "/images/doctors/doc-5.jpg",   # Dr. Vikramaditya Sen (M)
    "/images/doctors/doc-6.jpg",   # Dr. Sunita Krishnan (F)
    "/images/doctors/doc-7.jpg",   # Dr. Rajeshwar Gupta (M)
    "/images/doctors/doc-8.jpg",   # Dr. Farhan Siddiqui (M)
    "/images/doctors/doc-9.jpg",   # Dr. Arjun Malhotra (M)
    "/images/doctors/doc-10.jpg",  # Dr. Snehal Kulkarni (F)
    "/images/doctors/doc-11.jpg",  # Dr. Meenakshi Iyer (F)
    "/images/doctors/doc-4.jpg",   # Dr. Siddharth Bose (M)
    "/images/doctors/doc-1.jpg",   # Dr. Sameer Joshi (M)
    "/images/doctors/doc-2.jpg",   # Dr. Nandini Rao (F)
    "/images/doctors/doc-3.jpg",   # Dr. Anjali Verma (F)
    "/images/doctors/doc-8.jpg",   # Dr. Vivek Menon (M)
    "/images/doctors/doc-17.jpg",  # Dr. Shalini Chawla (F)
    "/images/doctors/doc-6.jpg",   # Dr. Pallavi Banerjee (F)
    "/images/doctors/doc-5.jpg",   # Dr. Devendra Hegde (M)
    "/images/doctors/doc-10.jpg",  # Dr. Ayesha Qureshi (F)
]


# Demo hospital locations (New Delhi) so verified doctors can be sorted by distance.
HOSPITAL_LOCATIONS: dict[str, tuple[str, str, float, float]] = {
    "MediCare Heart & Vascular Institute": ("New Delhi", "Block B, Saket", 28.5245, 77.2066),
    "Sunrise City Medical Centre": ("New Delhi", "Sarita Vihar", 28.5402, 77.2830),
    "MediCare Skin & Wellness Clinic": ("New Delhi", "Greater Kailash II", 28.5310, 77.2440),
    "Metro Multispeciality Hospital": ("New Delhi", "Preet Vihar", 28.6415, 77.2950),
    "MediCare Neurosciences Centre": ("New Delhi", "Vasant Kunj", 28.5200, 77.1580),
    "St. Jude Clinical Hospital": ("New Delhi", "Karol Bagh", 28.6519, 77.1909),
    "MediCare Central Hospital": ("New Delhi", "Connaught Place", 28.6315, 77.2167),
    "City Care Polyclinic": ("New Delhi", "Lajpat Nagar", 28.5677, 77.2433),
    "MediCare Bone & Joint Institute": ("New Delhi", "Dwarka Sector 10", 28.5810, 77.0580),
    "Sahyadri Medical Centre": ("New Delhi", "Rajouri Garden", 28.6492, 77.1220),
    "MediCare ENT & Head-Neck Centre": ("New Delhi", "Hauz Khas", 28.5494, 77.2001),
    "Eastside General Hospital": ("New Delhi", "Mayur Vihar Phase 1", 28.6046, 77.2920),
    "MediCare Digestive Health Wing": ("New Delhi", "Rohini Sector 9", 28.7160, 77.1170),
    "MediCare Mother & Child Care": ("New Delhi", "Janakpuri", 28.6219, 77.0878),
    "MediCare Women's Wellness Centre": ("New Delhi", "Defence Colony", 28.5733, 77.2310),
    "MediCare Behavioral Health Centre": ("New Delhi", "Pitampura", 28.7034, 77.1320),
}


def _apply_location(doc: Doctor) -> None:
    loc = HOSPITAL_LOCATIONS.get(doc.hospital)
    if loc and doc.latitude is None:
        doc.city, doc.address, doc.latitude, doc.longitude = loc


def seed_database() -> None:
    """Populate 20 doctors and 14 days of appointment slots idempotently."""
    db = SessionLocal()
    try:
        existing_doctors = {doc.name: doc for doc in db.query(Doctor).all()}
        doctors_to_process: list[Doctor] = []

        for idx, item in enumerate(DOCTORS_SEED):
            portrait_url = (
                DOCTOR_PORTRAITS[idx]
                if idx < len(DOCTOR_PORTRAITS)
                else _avatar_data_uri(item["initials"])
            )
            if item["name"] in existing_doctors:
                existing_doc = existing_doctors[item["name"]]
                existing_doc.photo_url = portrait_url
                if existing_doc.hospital != item["hospital"]:  # keep renamed demo hospitals in sync
                    existing_doc.hospital = item["hospital"]
                    existing_doc.latitude = None
                _apply_location(existing_doc)
                doctors_to_process.append(existing_doc)
                continue

            doc = Doctor(
                name=item["name"],
                specialty=item["specialty"],
                qualification=item["qualification"],
                experience_years=item["experience_years"],
                bio=item["bio"],
                photo_url=portrait_url,
                fee=item["fee"],
                hospital=item["hospital"],
                languages=item["languages"],
                rating=item["rating"],
                available_days=item["available_days"],
                reviews=item["reviews"],
            )
            _apply_location(doc)
            db.add(doc)
            db.flush()
            doctors_to_process.append(doc)

        today = date.today()
        for doc in doctors_to_process:
            existing_slot_keys = {
                (s.date, s.start_time)
                for s in db.query(AppointmentSlot)
                .filter(AppointmentSlot.doctor_id == doc.id, AppointmentSlot.date >= today)
                .all()
            }
            available_set = set(doc.available_days or [])

            for day_offset in range(14):
                slot_date = today + timedelta(days=day_offset)
                day_abbr = slot_date.strftime("%a")
                if day_abbr not in available_set:
                    continue

                for start_time, end_time in DAILY_SLOTS:
                    if (slot_date, start_time) in existing_slot_keys:
                        continue
                    db.add(
                        AppointmentSlot(
                            doctor_id=doc.id,
                            date=slot_date,
                            start_time=start_time,
                            end_time=end_time,
                            is_booked=False,
                        )
                    )

        db.commit()
        print(f"Seeded {len(doctors_to_process)} doctors with 14-day appointment slots successfully.")

        # Seed 1 admin + 1 demo patient + 3 doctor RBAC accounts idempotently
        rbac_accounts = [
            ("Hospital Admin", "admin@medicare.local", "+919000000000", "Admin@123", "admin", None),
            ("Dr. Aarav Sharma", "doctor1@medicare.local", "+919000000001", "Doctor@123", "doctor", doctors_to_process[0].id),
            ("Dr. Priya Nair", "doctor2@medicare.local", "+919000000002", "Doctor@123", "doctor", doctors_to_process[1].id),
            ("Demo Patient", "patient@medicare.local", "+919000000010", "Patient@123", "patient", None),
            ("Dr. Kavita Deshmukh", "doctor3@medicare.local", "+919000000003", "Doctor@123", "doctor", doctors_to_process[2].id),
        ]
        for full_name, email, phone, raw_pw, role, doc_id in rbac_accounts:
            existing_u = db.query(User).filter(User.email == email).first()
            if not existing_u:
                db.add(
                    User(
                        full_name=full_name,
                        email=email,
                        phone=phone,
                        password_hash=hash_password(raw_pw),
                        role=role,
                        doctor_id=doc_id,
                    )
                )
            else:
                existing_u.role = role
                existing_u.doctor_id = doc_id
        db.commit()
        print("Seeded admin and 3 doctor RBAC accounts successfully.")
        try:
            from scripts.embed_doctors import embed_all_doctors

            embed_all_doctors()
        except Exception as emb_exc:
            print(f"Skipping doctor embeddings during seed: {emb_exc}")
    except Exception as exc:
        db.rollback()
        raise RuntimeError(f"Seed failed: {exc}") from exc
    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
