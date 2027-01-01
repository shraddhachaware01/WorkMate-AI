"""Fill an empty database with synthetic data. Run: python -m app.database.seed"""
import csv
import random
import sys
from datetime import date, timedelta

from sqlalchemy import select

from app.ai.rag import extractor, ingestion
from app.api.routes import ALLOCATION
from app.config import ROOT, get_settings
from app.database.session import SessionLocal
from app.models import (Attendance, Department, Document, Employee, LeaveBalance, LeaveRequest, User)
from app.services.leave import working_days
from app.services.security import hash_password

DEPARTMENTS = ["Engineering", "Finance", "HR", "IT Support", "Marketing"]
FIRST = "Aarav Diya Vihaan Ananya Kabir Isha Rohan Meera Arjun Sara Dev Nisha Om Tara Yash Riya Neil Pooja Aditya Kiran".split()
CATEGORY = {"It Security Policy": "IT", "Expense Policy": "Finance", "Onboarding Guide": "General",
            "Code Of Conduct": "General"}
LAST = "Sharma Patil Iyer Khan Deshmukh Nair Joshi Das Kulkarni Fernandes".split()


def seed(db, password: str) -> None:
    rng = random.Random(42)
    today = date.today()
    departments = {n: Department(name=n) for n in DEPARTMENTS}
    db.add_all(departments.values())
    db.flush()
    hashed = hash_password(password)  # one hash for all demo accounts keeps seeding fast
    employees = []
    for i in range(100):
        role = "employee"
        if i == 0:
            email, name, dept = "employee@technova.example", "Asha Demo", "Engineering"
        elif i == 1:
            email, name, dept, role = "hr@technova.example", "Harish Demo", "HR", "hr"
        else:
            name = f"{FIRST[i % 20]} {LAST[(i + i // 20) % 10]}"
            email, dept = f"user{i:03d}@technova.example", DEPARTMENTS[i % 5]
        user = User(email=email, password_hash=hashed, role=role)
        user.employee = Employee(full_name=name, department=departments[dept],
                                 title="HR Manager" if role == "hr" else "Associate",
                                 joined_on=today - timedelta(days=rng.randint(200, 1500)))
        db.add(user)
        employees.append(user.employee)
    db.flush()

    used: dict[tuple[int, str], int] = {}
    for i in range(200):  # two non-overlapping requests per employee
        employee = employees[i % 100]
        kind = rng.choice(list(ALLOCATION))
        offset = -rng.randint(20, 120) if i < 100 else rng.randint(20, 90)
        start = today + timedelta(offset)
        start += timedelta(days={5: 2, 6: 1}.get(start.weekday(), 0))
        end = start + timedelta(days=rng.randint(0, 1))
        days = working_days(start, end)
        status = rng.choice(["approved", "approved", "rejected"]) if i < 100 else \
            rng.choice(["pending", "cancelled"])
        if status == "approved":
            used[employee.id, kind] = used.get((employee.id, kind), 0) + days
        db.add(LeaveRequest(employee_id=employee.id, leave_type=kind, start_date=start, end_date=end,
                            days=days, reason="Synthetic sample request", status=status))
    for employee in employees:
        db.add_all(LeaveBalance(employee_id=employee.id, leave_type=k, allocated=v,
                                used=used.get((employee.id, k), 0)) for k, v in ALLOCATION.items())

    weekdays, day = [], today - timedelta(1)
    while len(weekdays) < 5:
        if day.weekday() < 5:
            weekdays.append(day)
        day -= timedelta(1)
    for employee in employees:
        db.add_all(Attendance(employee_id=employee.id, day=d,
                              status=rng.choices(["present", "remote", "absent"], [75, 20, 5])[0])
                   for d in weekdays)

    for path in sorted((ROOT / "data" / "policies").glob("*.md")):
        title = path.stem.replace("_", " ").title()
        ingestion.add_document(db, title, path.name, extractor.extract(path.name, path.read_bytes()),
                               CATEGORY.get(title, "HR"))
    db.commit()


def export_csv(db) -> None:
    with open(ROOT / "data" / "synthetic_data" / "employees.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["name", "email", "department", "role"])
        for e in db.scalars(select(Employee).order_by(Employee.id)):
            writer.writerow([e.full_name, e.user.email, e.department.name, e.user.role])


if __name__ == "__main__":
    password = get_settings().demo_password
    if len(password) < 8 or password.startswith("replace-"):
        sys.exit("Set DEMO_PASSWORD in .env (8+ characters)")
    with SessionLocal() as db:
        if db.scalar(select(User.id).limit(1)):
            for d in db.scalars(select(Document)):  # categorise documents from v0.1
                if d.category == "General" and d.uploaded_by is None:
                    d.category = CATEGORY.get(d.title, "HR")
            if get_settings().restore_seed_docs:
                print(f"Restored {ingestion.restore_seed_documents(db)} archived seed documents.")
            print(f"Already seeded. Rebuilt search index for {ingestion.reindex_all(db)} documents.")
        else:
            seed(db, password)
            print(f"Seeded 100 employees and {len(list(db.scalars(select(Document.id))))} policy documents.")
            print("Sign in as employee@technova.example or hr@technova.example with DEMO_PASSWORD.")
        if "--export" in sys.argv:
            export_csv(db)
