"""All leave business rules live here. The AI can only reach them through these functions."""
from datetime import date, timedelta

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models import AuditLog, Employee, LeaveBalance, LeaveRequest, User
from app.schemas import LeaveInput


def audit(db: Session, user_id: int | None, action: str, detail: str = "") -> None:
    db.add(AuditLog(user_id=user_id, action=action, detail=detail[:300]))


def working_days(start: date, end: date) -> int:
    return sum((start + timedelta(i)).weekday() < 5 for i in range((end - start).days + 1))


def balances(db: Session, employee_id: int) -> list[dict]:
    pending: dict[str, int] = {}
    for r in db.scalars(select(LeaveRequest).where(LeaveRequest.employee_id == employee_id,
                                                   LeaveRequest.status == "pending")):
        pending[r.leave_type] = pending.get(r.leave_type, 0) + r.days
    rows = db.scalars(select(LeaveBalance).where(LeaveBalance.employee_id == employee_id)
                      .order_by(LeaveBalance.leave_type))
    return [{"leave_type": b.leave_type, "allocated": b.allocated, "used": b.used,
             "pending": pending.get(b.leave_type, 0),
             "available": b.allocated - b.used - pending.get(b.leave_type, 0)} for b in rows]


def check_request(db: Session, employee: Employee, data: LeaveInput,
                  ignore_id: int | None = None) -> int:
    """Return the number of working days, or raise with a readable reason."""
    days = working_days(data.start_date, data.end_date)
    if days == 0:
        raise HTTPException(422, "Those dates are all weekend days")
    if data.start_date < date.today() and data.leave_type != "sick":
        raise HTTPException(422, "Only sick leave can start in the past")
    overlap = select(LeaveRequest).where(
        LeaveRequest.employee_id == employee.id,
        LeaveRequest.status.in_(["pending", "approved"]),
        LeaveRequest.start_date <= data.end_date, LeaveRequest.end_date >= data.start_date)
    if ignore_id:
        overlap = overlap.where(LeaveRequest.id != ignore_id)
    if db.scalars(overlap).first():
        raise HTTPException(409, "You already have leave on some of those dates")
    available = next((b["available"] for b in balances(db, employee.id)
                      if b["leave_type"] == data.leave_type), 0)
    if days > available:
        raise HTTPException(422, f"Not enough {data.leave_type} leave: need {days}, have {available}")
    return days


def create_draft(db: Session, employee: Employee, data: LeaveInput) -> LeaveRequest:
    days = check_request(db, employee, data)
    request = LeaveRequest(employee_id=employee.id, days=days, **data.model_dump())
    db.add(request)
    db.flush()
    return request


def _own(db: Session, user: User, request_id: int) -> LeaveRequest:
    request = db.get(LeaveRequest, request_id)
    if not request or request.employee_id != user.employee.id:
        raise HTTPException(404, "Leave request not found")  # do not reveal other people's ids
    return request


def _transition(db: Session, request_id: int, old: str, **values) -> None:
    """Change status only if nobody else changed it first."""
    changed = db.execute(update(LeaveRequest).where(
        LeaveRequest.id == request_id, LeaveRequest.status == old).values(**values)).rowcount
    if not changed:
        raise HTTPException(409, f"This request is no longer {old}")


def _lock_employee(db: Session, employee_id: int) -> None:
    """Serialise balance checks per employee (PostgreSQL row lock)."""
    db.execute(select(Employee.id).where(Employee.id == employee_id).with_for_update())


def confirm(db: Session, user: User, request_id: int) -> LeaveRequest:
    request = _own(db, user, request_id)
    _lock_employee(db, request.employee_id)
    check_request(db, user.employee, LeaveInput(
        leave_type=request.leave_type, start_date=request.start_date,
        end_date=request.end_date, reason=request.reason), ignore_id=request.id)
    _transition(db, request.id, "draft", status="pending")
    audit(db, user.id, "leave.submitted", f"request {request.id}")
    db.commit()
    db.refresh(request)
    return request


def cancel(db: Session, user: User, request_id: int) -> LeaveRequest:
    request = _own(db, user, request_id)
    if request.status not in ("draft", "pending"):
        raise HTTPException(409, "Only draft or pending requests can be cancelled")
    _transition(db, request.id, request.status, status="cancelled")
    audit(db, user.id, "leave.cancelled", f"request {request.id}")
    db.commit()
    db.refresh(request)
    return request


def decide(db: Session, hr: User, request_id: int, decision: str, note: str) -> LeaveRequest:
    request = db.get(LeaveRequest, request_id)
    if not request:
        raise HTTPException(404, "Leave request not found")
    if request.employee_id == hr.employee.id:
        raise HTTPException(403, "You cannot decide your own leave request")
    _lock_employee(db, request.employee_id)
    _transition(db, request.id, "pending", status=decision, decided_by=hr.id, decision_note=note)
    if decision == "approved":
        changed = db.execute(update(LeaveBalance).where(
            LeaveBalance.employee_id == request.employee_id,
            LeaveBalance.leave_type == request.leave_type,
            LeaveBalance.used + request.days <= LeaveBalance.allocated)
            .values(used=LeaveBalance.used + request.days)).rowcount
        if not changed:
            db.rollback()
            raise HTTPException(409, "The employee no longer has enough balance")
    audit(db, hr.id, f"leave.{decision}", f"request {request.id}")
    db.commit()
    db.refresh(request)
    return request


def serialize(r: LeaveRequest) -> dict:
    return {"id": r.id, "employee": r.employee.full_name if r.employee else "", "leave_type": r.leave_type,
            "start_date": r.start_date.isoformat(), "end_date": r.end_date.isoformat(), "days": r.days,
            "reason": r.reason, "status": r.status, "note": r.decision_note}
