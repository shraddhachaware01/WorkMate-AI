from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import ROOT, get_settings

url = get_settings().database_url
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
