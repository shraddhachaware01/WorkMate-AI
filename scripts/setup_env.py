"""Create .env with random secrets. Never overwrites an existing .env."""
import secrets
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
target = root / ".env"
if target.exists():
    sys.exit(".env already exists, nothing changed.")

sqlite = "--sqlite" in sys.argv
db_password = secrets.token_hex(16)
demo_password = "Demo-" + secrets.token_urlsafe(9)
url = ("sqlite:///./workmate.db" if sqlite
       else f"postgresql+psycopg://workmate:{db_password}@localhost:5432/workmate")

target.write_text(f"""JWT_SECRET={secrets.token_hex(32)}
DEMO_PASSWORD={demo_password}
POSTGRES_PASSWORD={db_password}
DATABASE_URL={url}
QDRANT_URL=
OPENAI_API_KEY=
OPENAI_CHAT_MODEL=gpt-4o-mini
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
CORS_ORIGINS=http://localhost:5173
""", encoding="utf-8")
print(f"Created .env\nDemo password for seeded accounts: {demo_password}")
