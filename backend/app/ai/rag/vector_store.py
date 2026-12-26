
"""Qdrant vector storage for WorkMate AI."""

from functools import lru_cache
from pathlib import Path

from qdrant_client import QdrantClient, models as qm

from app.ai.rag import embeddings
from app.config import get_settings

COLLECTION_NAME = "workmate_chunks"


@lru_cache(maxsize=1)
def client() -> QdrantClient:
    """Create one reusable Qdrant client."""
    settings = get_settings()

    if settings.qdrant_url:
        return QdrantClient(url=settings.qdrant_url)

    path = settings.qdrant_path

    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)

    return QdrantClient(path=path)


def collection() -> str:
    """One collection per embedding space, so switching provider/model (or going
    offline) never mixes vectors of different dimensions in one collection."""
    return f"{COLLECTION_NAME}_{embeddings.space()}"


def _ensure_collection(vector_size: int) -> None:
    """Create the collection when it does not exist."""
    db = client()
    name = collection()

    if not db.collection_exists(name):
        db.create_collection(
            collection_name=name,
            vectors_config=qm.VectorParams(
                size=vector_size,
                distance=qm.Distance.COSINE,
            ),
        )


def upsert(rows: list[tuple[int, list[float], dict]]) -> None:
    """Insert or update document chunk vectors."""
    if not rows:
        return

    _ensure_collection(len(rows[0][1]))

    client().upsert(
        collection_name=collection(),
        points=[
            qm.PointStruct(
                id=point_id,
                vector=vector,
                payload=payload,
            )
            for point_id, vector, payload in rows
        ],
        wait=True,
    )


def delete_document(document_id: int) -> None:
    """Delete all vectors belonging to a document."""
    db = client()
    name = collection()

    if not db.collection_exists(name):
        return

    db.delete(
        collection_name=name,
        points_selector=qm.FilterSelector(
            filter=qm.Filter(
                must=[
                    qm.FieldCondition(
                        key="doc_id",
                        match=qm.MatchValue(value=document_id),
                    )
                ]
            )
        ),
        wait=True,
    )


def reset() -> None:
    """Delete the vector collection before rebuilding the index."""
    db = client()
    name = collection()

    if db.collection_exists(name):
        db.delete_collection(collection_name=name)


def count() -> int:
    """Return the number of vectors in the collection."""
    db = client()
    name = collection()

    if not db.collection_exists(name):
        return 0

    result = db.count(
        collection_name=name,
        exact=True,
    )

    return result.count


def search(
    vector: list[float],
    document_ids: list[int],
) -> list[tuple[int, float]]:
    """Search vectors belonging only to the requested documents."""
    if not document_ids:
        return []

    db = client()
    name = collection()

    if not db.collection_exists(name):
        return []

    results = db.query_points(
        collection_name=name,
        query=vector,
        query_filter=qm.Filter(
            must=[
                qm.FieldCondition(
                    key="doc_id",
                    match=qm.MatchAny(any=document_ids),
                )
            ]
        ),
        limit=1000,
        with_payload=True,
    )

    return [
        (int(point.id), float(point.score))
        for point in results.points
    ]
