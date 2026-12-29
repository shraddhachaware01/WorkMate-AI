from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import ROOT, get_settings

def normalize_database_url(url: str) -> str:
    """Make hosted-Postgres URLs work with the installed psycopg v3 driver.

    Providers such as Neon hand out ``postgresql://...`` (or the older
    ``postgres://...``), which SQLAlchemy would route to psycopg2 -- not
    installed here. Rewrite the scheme to ``postgresql+psycopg://`` and keep
    everything else (credentials, host, query params like sslmode=require)
    exactly as given. URLs that already name a driver, and SQLite URLs,
    are returned unchanged. Alembic uses this same engine, so migrations
    get the normalized URL too.
    """
    for prefix in ("postgresql://", "postgres://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url.removeprefix(prefix)
    return url


url = normalize_database_url(get_settings().database_url)
if url.startswith("sqlite:///./"):  # keep the file in the project folder
    url = f"sqlite:///{(ROOT / url.removeprefix('sqlite:///./')).as_posix()}"

engine = create_engine(url, pool_pre_ping=True,
                       connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
SessionLocal = sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    with SessionLocal() as db:
        yield db
