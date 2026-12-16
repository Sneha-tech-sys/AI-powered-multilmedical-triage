from functools import lru_cache
import json
import logging
from typing import Any
import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.services.embedding_service import embed_text

logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def is_pgvector_enabled_for_url(_db_url: str) -> bool:
    """Placeholder key; prefer session check via has_pgvector(db)."""
    return False


def has_pgvector(db: Session) -> bool:
    """Return True if the pgvector extension is installed in the current database."""
    try:
        row = db.execute(
            text("SELECT 1 FROM pg_extension WHERE extname = 'vector'")
        ).first()
        return row is not None
    except Exception:
        return False


def format_pgvector_literal(embedding: list[float]) -> str:
    """Format a float list as a pgvector literal string '[v1,v2,...]'."""
    return "[" + ",".join(f"{float(v):.6f}" for v in embedding) + "]"


def insert_knowledge_chunks(
    db: Session,
    chunks: list[tuple[str, str, list[float]]],
) -> int:
    """Insert (content, source, embedding) rows into medical_knowledge."""
    if not chunks:
        return 0

    use_vector = has_pgvector(db)
    for content, source, emb in chunks:
        if use_vector:
            db.execute(
                text(
                    "INSERT INTO medical_knowledge (content, embedding, source) "
                    "VALUES (:content, CAST(:embedding AS vector), :source)"
                ),
                {
                    "content": content,
                    "embedding": format_pgvector_literal(emb),
                    "source": source,
                },
            )
        else:
            db.execute(
                text(
                    "INSERT INTO medical_knowledge (content, embedding, source) "
                    "VALUES (:content, CAST(:embedding AS jsonb), :source)"
                ),
                {
                    "content": content,
                    "embedding": json.dumps(emb),
                    "source": source,
                },
            )
    db.commit()
    return len(chunks)


def retrieve_medical_knowledge(
    db: Session,
    query: str,
    limit: int = 3,
    min_similarity: float | None = None,
) -> tuple[str, list[dict[str, str]]]:
    """Retrieve top-K relevant medical knowledge snippets via pgvector or NumPy cosine fallback.

    Snippets below `min_similarity` (cosine) are dropped: an off-topic snippet in the prompt makes the
    model answer a different question than the one asked, which is worse than no snippet at all.
    """
    if not query or not query.strip():
        return "", []
    threshold = get_settings().RAG_MIN_SIMILARITY if min_similarity is None else min_similarity

    try:
        query_emb = embed_text(query)
        use_vector = has_pgvector(db)

        rows: list[tuple[str, str]] = []
        if use_vector:
            vec_lit = format_pgvector_literal(query_emb)
            res = db.execute(
                text(
                    "SELECT content, source, 1 - (embedding <=> CAST(:qvec AS vector)) AS similarity "
                    "FROM medical_knowledge "
                    "WHERE embedding IS NOT NULL "
                    "ORDER BY embedding <=> CAST(:qvec AS vector) LIMIT :lim"
                ),
                {"qvec": vec_lit, "lim": limit},
            ).fetchall()
            rows = [(r[0], r[1]) for r in res if float(r[2]) >= threshold]
        else:
            all_rows = db.execute(
                text(
                    "SELECT content, source, embedding FROM medical_knowledge "
                    "WHERE embedding IS NOT NULL"
                )
            ).fetchall()
            if all_rows:
                q_arr = np.asarray(query_emb, dtype=np.float32)
                q_norm = np.linalg.norm(q_arr) or 1.0
                scored: list[tuple[float, str, str]] = []
                for content, source, emb in all_rows:
                    if not emb:
                        continue
                    v_arr = np.asarray(emb, dtype=np.float32)
                    if v_arr.shape != q_arr.shape:
                        continue
                    v_norm = np.linalg.norm(v_arr) or 1.0
                    sim = float(np.dot(q_arr, v_arr) / (q_norm * v_norm))
                    scored.append((sim, content, source))
                scored.sort(key=lambda item: item[0], reverse=True)
                rows = [(content, source) for sim, content, source in scored[:limit] if sim >= threshold]

        if not rows:
            return "", []

        context_lines: list[str] = []
        sources: list[dict[str, str]] = []
        for idx, (content, source) in enumerate(rows, start=1):
            snippet = content.strip()
            short_snippet = snippet[:220] + ("..." if len(snippet) > 220 else "")
            context_lines.append(f"[{idx}] Source: {source}\n{snippet}")
            sources.append({"source": source, "snippet": short_snippet})

        return "\n\n".join(context_lines), sources
    except Exception as exc:
        logger.warning("RAG retrieval failed (%s); continuing without RAG context.", exc)
        return "", []
