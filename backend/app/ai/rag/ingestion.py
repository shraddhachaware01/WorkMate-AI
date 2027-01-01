
"""Database rows are the source of truth; the Qdrant index can always be rebuilt from them."""

from sqlalchemy import delete, func, select

from app.ai.rag import embeddings, vector_store
from app.ai.rag.chunking import chunk
from app.config import get_settings
from app.models import Document, DocumentChunk


def index(db, document: Document) -> int:
    """Create fresh chunks and embeddings for one document."""
    settings = get_settings()

    parts = chunk(
        document.content,
        settings.chunk_size,
        settings.chunk_overlap
    )

    if not parts:
        raise ValueError("No readable text in this document")

    # Delete old vectors and database chunks.
    vector_store.delete_document(document.id)

    db.execute(
        delete(DocumentChunk).where(
            DocumentChunk.document_id == document.id
        )
    )

    # Create new database chunks.
    rows = [
        DocumentChunk(
            document_id=document.id,
            position=i,
            section=part.section[:160],
            page=part.page,
            text=part.text
        )
        for i, part in enumerate(parts)
    ]

    db.add_all(rows)
    db.flush()

    # Generate embeddings using the configured provider.
    vectors = embeddings.embed([
        f"{document.title}. {row.section}. {row.text}"
        for row in rows
    ])

    # Save vectors in the active Qdrant collection.
    vector_store.upsert([
        (row.id, vector, {"doc_id": document.id})
        for row, vector in zip(rows, vectors)
    ])

    document.chunk_count = len(rows)

    return len(rows)


def add_document(
    db,
    title: str,
    filename: str,
    text: str,
    category: str = "General",
    user_id: int | None = None
) -> Document:
    """Uploading an existing title creates the next version and retires the old one."""

    latest = db.scalar(
        select(func.max(Document.version)).where(
            Document.title == title
        )
    ) or 0

    previous = list(
        db.scalars(
            select(Document).where(
                Document.title == title,
                Document.is_active
            )
        )
    )

    document = Document(
        title=title,
        filename=filename,
        content=text,
        category=category,
        version=latest + 1,
        uploaded_by=user_id
    )

    db.add(document)
    db.flush()

    index(db, document)

    for old in previous:
        archive(db, old)

    return document


def archive(db, document: Document) -> None:
    """Archive a document and remove its active vector entries."""
    document.is_active = False
    vector_store.delete_document(document.id)


def reindex_all(db) -> int:
    """Rebuild the active embedding collection from database documents."""
    vector_store.reset()

    documents = list(
        db.scalars(
            select(Document).where(Document.is_active)
        )
    )

    for document in documents:
        index(db, document)

    db.commit()

    return len(documents)


def index_ready(db) -> bool:
    """Check whether all active database chunks have corresponding vectors."""
    expected = db.scalar(
        select(func.count(DocumentChunk.id))
        .join(Document)
        .where(Document.is_active)
    )

    return (
        vector_store.count() >= (expected or 0)
        and bool(expected)
    )


def restore_seed_documents(db) -> int:
    """Reactivate archived seed policies and re-index them. Idempotent.

    Only seed documents (uploaded_by is None, title matches a file in
    data/policies) are restored, and only when no active version of that
    title exists -- a newer uploaded version is never shadowed.
    """
    from app.config import ROOT

    seed_titles = {path.stem.replace("_", " ").title()
                   for path in (ROOT / "data" / "policies").glob("*.md")}
    active_titles = set(db.scalars(select(Document.title).where(Document.is_active)))
    restored = 0
    for document in db.scalars(select(Document).where(
            Document.uploaded_by.is_(None), Document.is_active.is_(False))):
        if document.title in seed_titles and document.title not in active_titles:
            document.is_active = True
            index(db, document)
            active_titles.add(document.title)
            restored += 1
    if restored:
        db.commit()
    return restored
