import os
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

# Tests never touch your real data or call OpenAI. Set TEST_DATABASE_URL to use PostgreSQL
# (point it at an EMPTY throwaway database: its tables are dropped).
os.environ.update(
    JWT_SECRET="test-only-secret-" + "x" * 32,
    DATABASE_URL=os.environ.get("TEST_DATABASE_URL", "sqlite:///./test_workmate.db"),
    QDRANT_URL="", QDRANT_PATH=":memory:", OPENAI_API_KEY="")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database.seed import seed  # noqa: E402
from app.database.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services import security  # noqa: E402

PASSWORD = "Test-password-123"


@pytest.fixture(scope="session", autouse=True)
def database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db, PASSWORD)
    yield
    Base.metadata.drop_all(engine)
    engine.dispose()
    (ROOT / "test_workmate.db").unlink(missing_ok=True)


@pytest.fixture(autouse=True)
def fresh_limits():
    security._hits.clear()


@pytest.fixture
def client():
    return TestClient(app)


def auth(client, email):
    response = client.post("/api/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture
def employee(client):
    return auth(client, "employee@technova.example")


@pytest.fixture
def hr(client):
    return auth(client, "hr@technova.example")


def weekday(weeks_ahead: int) -> str:
    """A Monday far in the future, so it never clashes with seed data."""
    today = date.today()
    return (today + timedelta(days=7 - today.weekday(), weeks=weeks_ahead)).isoformat()
