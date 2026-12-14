import json
import logging
import re
from typing import Any
import numpy as np
from rank_bm25 import BM25Okapi
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.models.doctor import Doctor
from app.services.doctor_match_service import SPECIALTY_KEYWORDS, match_specialties_from_text
from app.services.embedding_service import embed_text
from app.services.rag_service import format_pgvector_literal, has_pgvector

logger = logging.getLogger(__name__)


def build_doctor_search_document(doctor: Doctor) -> str:
    """Build combined doctor text (name + specialty + bio + languages + conditions_treated)."""
    conditions = SPECIALTY_KEYWORDS.get(doctor.specialty, [])
    conditions_str = ", ".join(conditions[:20])
    languages_str = ", ".join(doctor.languages or [])
    return (
        f"{doctor.name}. Specialty: {doctor.specialty}. "
        f"Qualification: {doctor.qualification}. Hospital: {doctor.hospital}. "
        f"Languages: {languages_str}. Bio: {doctor.bio} "
        f"Conditions treated: {conditions_str}."
    )


def update_doctor_embedding(db: Session, doctor_id: int, embedding: list[float]) -> None:
    """Persist a doctor's 1536-dim profile_embedding in pgvector or JSONB column."""
    if has_pgvector(db):
        db.execute(
            text(
                "UPDATE doctors SET profile_embedding = CAST(:emb AS vector) WHERE id = :doc_id"
            ),
            {"emb": format_pgvector_literal(embedding), "doc_id": doctor_id},
        )
    else:
        db.execute(
            text(
                "UPDATE doctors SET profile_embedding = CAST(:emb AS jsonb) WHERE id = :doc_id"
            ),
            {"emb": json.dumps(embedding), "doc_id": doctor_id},
        )


def refresh_doctor_embedding(db: Session, doctor: Doctor) -> None:
    """Hook to regenerate and store a single doctor's profile embedding after updates."""
    doc_text = build_doctor_search_document(doctor)
    emb = embed_text(doc_text)
    update_doctor_embedding(db, doctor.id, emb)
    db.commit()


def _tokenize(text_val: str) -> list[str]:
    return re.findall(r"[a-zA-Z0-9\u0900-\u097F]+", (text_val or "").lower())


def _build_why_matched(query: str, doctor: Doctor, matched_specialties: list[str]) -> str:
    """Generate a concise human-readable explanation for why this doctor matched."""
    query_tokens = set(_tokenize(query))
    bio_tokens = set(_tokenize(f"{doctor.bio} {doctor.specialty} {' '.join(doctor.languages or [])}"))
    overlap = [tok for tok in query_tokens if len(tok) > 2 and tok in bio_tokens]

    reasons: list[str] = []
    if doctor.specialty in matched_specialties:
        reasons.append(f"Matches {doctor.specialty} for your symptoms")
    if overlap:
        reasons.append(f"keywords: {', '.join(overlap[:3])}")
    if not reasons:
        reasons.append(f"Semantic similarity with {doctor.specialty} profile ({doctor.experience_years} yrs exp)")
    return " • ".join(reasons) + f" — {doctor.bio[:110].rstrip('.')}..."


def semantic_doctor_search(
    db: Session,
    query: str,
    limit: int = 10,
) -> list[dict[str, Any]]:
    """Hybrid doctor search combining vector similarity + BM25 via Reciprocal Rank Fusion."""
    clean_query = (query or "").strip()
    doctors = db.query(Doctor).all()
    if not doctors:
        return []

    if not clean_query:
        doctors_sorted = sorted(doctors, key=lambda d: (d.rating, d.experience_years), reverse=True)
        return [
            {"doctor": d, "score": 1.0, "why_matched": f"Top rated {d.specialty}"}
            for d in doctors_sorted[:limit]
        ]

    doctors_by_id = {d.id: d for d in doctors}
    query_emb = embed_text(clean_query)

    # 1. Vector similarity ranking (top 20)
    vector_ranked_ids: list[int] = []
    if has_pgvector(db):
        vec_lit = format_pgvector_literal(query_emb)
        rows = db.execute(
            text(
                "SELECT id FROM doctors WHERE profile_embedding IS NOT NULL "
                "ORDER BY profile_embedding <=> CAST(:qvec AS vector) LIMIT 20"
            ),
            {"qvec": vec_lit},
        ).fetchall()
        vector_ranked_ids = [r[0] for r in rows]
    else:
        rows = db.execute(
            text("SELECT id, profile_embedding FROM doctors WHERE profile_embedding IS NOT NULL")
        ).fetchall()
        q_arr = np.asarray(query_emb, dtype=np.float32)
        q_norm = np.linalg.norm(q_arr) or 1.0
        scored_vec: list[tuple[float, int]] = []
        for doc_id, emb in rows:
            if not emb:
                continue
            v_arr = np.asarray(emb, dtype=np.float32)
            if v_arr.shape != q_arr.shape:
                continue
            v_norm = np.linalg.norm(v_arr) or 1.0
            sim = float(np.dot(q_arr, v_arr) / (q_norm * v_norm))
            scored_vec.append((sim, doc_id))
        scored_vec.sort(key=lambda item: item[0], reverse=True)
        vector_ranked_ids = [doc_id for _, doc_id in scored_vec[:20]]

    # 2. BM25 keyword search (expanded with multilingual symptom->specialty hints)
    matched_specialties = match_specialties_from_text(clean_query)
    expanded_query = f"{clean_query} {' '.join(matched_specialties)}"
    corpus_docs = [build_doctor_search_document(d) for d in doctors]
    tokenized_corpus = [_tokenize(doc_txt) for doc_txt in corpus_docs]
    bm25 = BM25Okapi(tokenized_corpus)
    bm25_scores = bm25.get_scores(_tokenize(expanded_query))
    bm25_ranked = sorted(
        zip(bm25_scores, [d.id for d in doctors]),
        key=lambda item: item[0],
        reverse=True,
    )
    bm25_ranked_ids = [doc_id for _, doc_id in bm25_ranked[:20]]

    # 3. Reciprocal Rank Fusion (RRF, k=60)
    rrf_scores: dict[int, float] = {d.id: 0.0 for d in doctors}
    k = 60.0
    for rank, doc_id in enumerate(vector_ranked_ids, start=1):
        rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    for rank, doc_id in enumerate(bm25_ranked_ids, start=1):
        rrf_scores[doc_id] = rrf_scores.get(doc_id, 0.0) + 1.0 / (k + rank)

    # Slight boost when multilingual clinical specialty rules explicitly matched
    for d in doctors:
        if d.specialty in matched_specialties:
            rrf_scores[d.id] += 0.008

    ranked_ids = sorted(
        rrf_scores.keys(),
        key=lambda did: (rrf_scores[did], doctors_by_id[did].rating),
        reverse=True,
    )

    results: list[dict[str, Any]] = []
    for doc_id in ranked_ids[:limit]:
        doc = doctors_by_id[doc_id]
        results.append(
            {
                "doctor": doc,
                "score": round(rrf_scores[doc_id], 5),
                "why_matched": _build_why_matched(clean_query, doc, matched_specialties),
            }
        )
    return results
