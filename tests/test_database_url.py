"""DATABASE_URL normalization for hosted Postgres (e.g. Neon).

All URLs here are fake examples; no real credentials.
"""

from app.database.session import normalize_database_url


def test_postgresql_url_gets_psycopg_driver_and_keeps_sslmode():
    url = "postgresql://demo_user:demo_pass@db.example.com:5432/workmate?sslmode=require"
    assert normalize_database_url(url) == (
        "postgresql+psycopg://demo_user:demo_pass@db.example.com:5432/workmate?sslmode=require"
    )


def test_postgres_url_gets_psycopg_driver():
    url = "postgres://demo_user:demo_pass@db.example.com/workmate"
    assert normalize_database_url(url) == (
        "postgresql+psycopg://demo_user:demo_pass@db.example.com/workmate"
    )


def test_url_with_driver_is_unchanged():
    url = "postgresql+psycopg://demo_user:demo_pass@db.example.com/workmate?sslmode=require"
    assert normalize_database_url(url) == url


def test_sqlite_url_is_unchanged():
    assert normalize_database_url("sqlite:///./workmate.db") == "sqlite:///./workmate.db"
    assert normalize_database_url("sqlite:////tmp/workmate.db") == "sqlite:////tmp/workmate.db"
