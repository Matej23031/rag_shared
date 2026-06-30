from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from qdrant_client import QdrantClient, models
from sqlalchemy import select
from sqlalchemy.orm import Session

from stayquery.config import Settings, get_settings
from stayquery.models import Document
from stayquery.openai_client import OpenAIProvider
from stayquery.schemas import RetrievalHit
from stayquery.utils import compact_snippet


class VectorIndexer:
    """Maintains the Qdrant read-side index from authoritative Postgres documents."""

    def __init__(
        self,
        settings: Settings | None = None,
        openai_provider: OpenAIProvider | None = None,
    ):
        self.settings = settings or get_settings()
        self.openai_provider = openai_provider or OpenAIProvider(self.settings)
        self.client = QdrantClient(url=self.settings.qdrant_url)

    def ensure_collection(self) -> None:
        """Create the Qdrant collection if it is not present yet."""

        exists = False
        try:
            exists = self.client.collection_exists(self.settings.qdrant_collection)
        except Exception:
            try:
                self.client.get_collection(self.settings.qdrant_collection)
                exists = True
            except Exception:
                exists = False
        if exists:
            return
        self.client.create_collection(
            collection_name=self.settings.qdrant_collection,
            vectors_config=models.VectorParams(
                size=self.settings.embedding_dimension,
                distance=models.Distance.COSINE,
            ),
        )

    def upsert_documents(self, documents: Iterable[Document], batch_size: int = 64) -> int:
        """Embed Postgres document text and upsert the vectors into Qdrant."""

        docs = list(documents)
        if not docs:
            return 0
        self.ensure_collection()
        count = 0
        for index in range(0, len(docs), batch_size):
            batch = docs[index : index + batch_size]
            vectors = self.openai_provider.embed_texts([doc.text for doc in batch])
            points = [
                models.PointStruct(
                    id=doc.doc_id,
                    vector=vector,
                    payload={
                        "doc_id": doc.doc_id,
                        "entity_id": doc.entity_id,
                        "entity_type": doc.entity_type,
                        "source_file": doc.source_file,
                        "section_path": doc.section_path,
                        "language": doc.language,
                        "content_hash": doc.content_hash,
                        **(doc.metadata_json or {}),
                    },
                )
                for doc, vector in zip(batch, vectors, strict=True)
            ]
            self.client.upsert(collection_name=self.settings.qdrant_collection, points=points)
            count += len(points)
        return count


class VectorRetriever:
    """Queries Qdrant and rehydrates results from Postgres before returning evidence."""

    def __init__(
        self,
        session: Session,
        settings: Settings | None = None,
        openai_provider: OpenAIProvider | None = None,
    ):
        self.session = session
        self.settings = settings or get_settings()
        self.openai_provider = openai_provider or OpenAIProvider(self.settings)
        self.client = QdrantClient(url=self.settings.qdrant_url)

    def retrieve(self, query: str, top_k: int | None = None) -> tuple[list[RetrievalHit], list[str]]:
        """Embed the user query, search Qdrant, and skip stale vector hits."""

        warnings: list[str] = []
        vector = self.openai_provider.embed_texts([query])[0]
        limit = top_k or self.settings.vector_top_k
        try:
            response = self.client.query_points(
                collection_name=self.settings.qdrant_collection,
                query=vector,
                limit=limit,
                with_payload=True,
            )
            points = response.points
        except Exception as exc:
            warnings.append(f"Qdrant retrieval failed: {exc}")
            return [], warnings

        doc_ids = [str(point.id) for point in points]
        docs = {
            doc.doc_id: doc
            for doc in self.session.scalars(select(Document).where(Document.doc_id.in_(doc_ids))).all()
        }
        hits: list[RetrievalHit] = []
        for rank, point in enumerate(points, start=1):
            doc_id = str(point.id)
            doc = docs.get(doc_id)
            if doc is None:
                warnings.append(f"Skipped stale Qdrant hit without Postgres document: {doc_id}")
                continue
            payload: dict[str, Any] = point.payload or {}
            if payload.get("content_hash") and payload.get("content_hash") != doc.content_hash:
                warnings.append(f"Skipped stale Qdrant hit with mismatched hash: {doc_id}")
                continue
            hits.append(_hit_from_doc(doc, "vector", rank, float(point.score), "qdrant"))
        return hits, warnings


def _hit_from_doc(
    doc: Document,
    mode: str,
    rank: int,
    score: float | None,
    source: str,
) -> RetrievalHit:
    """Convert a Postgres document row into the common retrieval-hit shape."""

    return RetrievalHit(
        mode=mode,  # type: ignore[arg-type]
        doc_id=doc.doc_id,
        entity_id=doc.entity_id,
        entity_type=doc.entity_type,
        source_file=doc.source_file,
        section_path=doc.section_path,
        title=doc.title,
        snippet=compact_snippet(doc.text),
        score=score,
        rank=rank,
        source=source,
        metadata=doc.metadata_json or {},
    )
