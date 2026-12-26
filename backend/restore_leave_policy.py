
from sqlalchemy import select

from app.database.session import SessionLocal
from app.models import Document
from app.ai.rag import ingestion

with SessionLocal() as db:
    documents = list(
        db.scalars(
            select(Document).where(Document.title == "Leave Policy")
        )
    )

    if not documents:
        raise ValueError("Leave Policy was not found.")

    active = [doc for doc in documents if doc.is_active]

    if active:
        raise ValueError("A Leave Policy version is already active.")

    document = max(documents, key=lambda doc: doc.version)

    document.is_active = True

    ingestion.index(db, document)

    db.commit()

    print(
        f"Restored {document.title} v{document.version} "
        f"with {document.chunk_count} chunks."
    )
