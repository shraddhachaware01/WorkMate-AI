"""Restore archived seed policies (public demo repair), env-flag gated."""
from sqlalchemy import select

from app.ai.rag import ingestion
from app.config import get_settings
from app.database.session import SessionLocal
from app.models import Document


def test_restore_flag_defaults_off():
    assert get_settings().restore_seed_docs is False


def test_restore_reactivates_archived_seed_documents():
    with SessionLocal() as db:
        seed_docs = list(db.scalars(select(Document).where(Document.uploaded_by.is_(None))))
        assert len(seed_docs) == 10
        victim = seed_docs[0]
        ingestion.archive(db, victim)
        db.commit()
        assert db.get(Document, victim.id).is_active is False

        restored = ingestion.restore_seed_documents(db)
        assert restored >= 1
        assert db.get(Document, victim.id).is_active is True
        active = list(db.scalars(select(Document).where(
            Document.uploaded_by.is_(None), Document.is_active)))
        assert len(active) == 10
        # Idempotent: second run restores nothing.
        assert ingestion.restore_seed_documents(db) == 0
