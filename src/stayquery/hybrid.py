from __future__ import annotations

from collections import defaultdict

from stayquery.schemas import RetrievalHit


def reciprocal_rank_fusion(
    sql_hits: list[RetrievalHit],
    vector_hits: list[RetrievalHit],
    limit: int,
    k: int = 60,
) -> list[RetrievalHit]:
    """Merge SQL and vector rankings using reciprocal rank fusion over shared document ids."""

    scores: dict[str, float] = defaultdict(float)
    by_doc: dict[str, RetrievalHit] = {}
    for hits in [sql_hits, vector_hits]:
        for hit in hits:
            scores[hit.doc_id] += 1.0 / (k + hit.rank)
            by_doc.setdefault(hit.doc_id, hit)

    fused = sorted(scores.items(), key=lambda item: item[1], reverse=True)[:limit]
    result: list[RetrievalHit] = []
    for rank, (doc_id, score) in enumerate(fused, start=1):
        hit = by_doc[doc_id].model_copy(update={"mode": "hybrid", "rank": rank, "score": score})
        result.append(hit)
    return result
