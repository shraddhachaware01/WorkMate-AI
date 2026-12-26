
from sqlalchemy import select, or_

from app.database.session import SessionLocal
from app.models import User
from app.config import get_settings
from app.services.security import hash_password

password = get_settings().demo_password

if len(password) < 8 or password.startswith("replace-"):
    raise ValueError("Set a valid DEMO_PASSWORD in .env first.")

with SessionLocal() as db:
    demo_users = db.scalars(
        select(User).where(
            or_(
                User.email.in_([
                    "employee@technova.example",
                    "hr@technova.example",
                ]),
                User.email.like("user___@technova.example"),
            )
        )
    ).all()

    new_hash = hash_password(password)

    for user in demo_users:
        user.password_hash = new_hash

    db.commit()

    print(f"Updated passwords for {len(demo_users)} demo accounts.")
