"""Generate and store 1536-dim profile embeddings for all doctors in the database."""

from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.database import SessionLocal
from app.models.doctor import Doctor
from app.services.doctor_search_service import build_doctor_search_document, update_doctor_embedding
from app.services.embedding_service import embed_batch


def embed_all_doctors() -> int:
    """Embed all doctors and persist profile_embedding column."""
    db = SessionLocal()
    try:
        doctors = db.query(Doctor).order_by(Doctor.id.asc()).all()
        if not doctors:
            print("No doctors found in database.")
            return 0

        docs_text = [build_doctor_search_document(doc) for doc in doctors]
        embeddings = embed_batch(docs_text)
        for doc, emb in zip(doctors, embeddings):
            update_doctor_embedding(db, doc.id, emb)

        db.commit()
        print(f"Embedded {len(doctors)} doctors into profile_embedding successfully.")
        return len(doctors)
    finally:
        db.close()


if __name__ == "__main__":
    embed_all_doctors()
