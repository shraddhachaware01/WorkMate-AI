from datetime import date
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai import llm
from app.ai.agents import assistant
from app.ai.llm.streaming import sse
from app.ai.rag import embeddings, extractor, ingestion
from app.database.session import SessionLocal, get_db
from app.models import (AgentExecution, Attendance, AuditLog, Conversation, Department, Document,
                        Employee, LeaveBalance, LeaveRequest, Message, User)
from app.schemas import ChatInput, Decision, LeaveInput, Login, Register
from app.services import leave
from app.services.security import (create_token, current_user, hash_password, hr_documents_writable,
                                   client_ip, hr_only, rate_limit,
                                   verify_password)

router = APIRouter(prefix="/api")
ALLOCATION = {"casual": 8, "sick": 10, "earned": 15}
CATEGORIES = ["General", "HR", "IT", "Finance"]
_DUMMY_HASH = hash_password("unused-password-for-equal-timing")


def profile(user: User) -> dict:
    e = user.employee
    return {"id": user.id, "email": user.email, "role": user.role, "full_name": e.full_name,
            "title": e.title, "department": e.department.name, "joined_on": e.joined_on.isoformat()}


def session_for(user: User) -> dict:
    return {"token": create_token(user), "user": profile(user)}


@router.get("/health")
def health(db: Session = Depends(get_db)):
    return {"status": "ok", "ai_mode": "llm" if llm.enabled() else "offline",
            "search": "semantic+keyword" if embeddings.is_semantic() else "keyword",
            "index_ready": ingestion.index_ready(db)}


@router.get("/departments")
def departments(db: Session = Depends(get_db)):
    return [d.name for d in db.scalars(select(Department).order_by(Department.name))]


@router.post("/auth/register", status_code=201)
def register(data: Register, request: Request, db: Session = Depends(get_db)):
    rate_limit(f"register:{client_ip(request)}", 5, 60)
    department = db.scalar(select(Department).where(Department.name == data.department))
    if not department:
        raise HTTPException(422, "Unknown department")
    user = User(email=data.email.lower(), password_hash=hash_password(data.password), role="employee")
    user.employee = Employee(full_name=data.full_name.strip(), department=department,
                             joined_on=date.today())
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")
    db.add_all(LeaveBalance(employee_id=user.employee.id, leave_type=k, allocated=v)
               for k, v in ALLOCATION.items())
    leave.audit(db, user.id, "auth.registered")
    db.commit()
    return session_for(user)


@router.post("/auth/login")
def login(data: Login, request: Request, db: Session = Depends(get_db)):
    rate_limit(f"login-ip:{client_ip(request)}", 30, 60)
    rate_limit(f"login:{client_ip(request)}:{data.email.lower()}", 8, 60)
    user = db.scalar(select(User).where(User.email == data.email.lower()))
    # always do the slow hash check, so timing does not reveal which emails exist
    valid = verify_password(data.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not valid:
        leave.audit(db, user.id if user else None, "auth.login_failed")
        db.commit()
        raise HTTPException(401, "Wrong email or password")
    leave.audit(db, user.id, "auth.login")
    db.commit()
    return session_for(user)


@router.get("/me")
def me(user: User = Depends(current_user)):
    return profile(user)


@router.get("/me/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    mine = user.employee.id
    attendance = dict(db.execute(select(Attendance.status, func.count())
                                 .where(Attendance.employee_id == mine)
                                 .group_by(Attendance.status)).all())
    rows = db.scalars(select(LeaveRequest).where(LeaveRequest.employee_id == mine,
                                                 LeaveRequest.status != "draft")
                      .order_by(LeaveRequest.id.desc()).limit(5))
    return {"balances": leave.balances(db, mine), "attendance": attendance,
            "requests": [leave.serialize(r) for r in rows]}


@router.get("/leave")
def my_leave(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(LeaveRequest).where(LeaveRequest.employee_id == user.employee.id)
                      .order_by(LeaveRequest.id.desc()))
    return {"balances": leave.balances(db, user.employee.id), "requests": [leave.serialize(r) for r in rows]}


@router.post("/leave/drafts", status_code=201)
def draft_leave(data: LeaveInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    request = leave.create_draft(db, user.employee, data)
    db.commit()
    db.refresh(request)
    return leave.serialize(request)


@router.post("/leave/{request_id}/confirm")
def confirm_leave(request_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return leave.serialize(leave.confirm(db, user, request_id))


@router.post("/leave/{request_id}/cancel")
def cancel_leave(request_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return leave.serialize(leave.cancel(db, user, request_id))


def _start_turn(db: Session, user: User, data: ChatInput) -> Conversation:
    if data.conversation_id:
        conversation = db.get(Conversation, data.conversation_id)
        if not conversation or conversation.user_id != user.id:
            raise HTTPException(404, "Conversation not found")
    else:
        conversation = Conversation(user_id=user.id, title=data.message[:80], agent_state={})
        db.add(conversation)
        db.flush()
    db.add(Message(conversation_id=conversation.id, role="user", content=data.message))
    db.commit()
    return conversation


def _turn(db: Session, user: User, conversation: Conversation, data: ChatInput, stream: bool):
    conversation_id = conversation.id
    for event in assistant.run(db, user, conversation, data.message, data.category, stream):
        if "token" in event:
            yield event
            continue
        reply, meta = event["done"]
        db.add(Message(conversation_id=conversation_id, role="assistant", content=reply, meta=meta))
        db.commit()
        yield {"conversation_id": conversation_id, "reply": reply, "meta": meta}


@router.post("/chat")
def chat(data: ChatInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rate_limit(f"chat:{user.id}", 30, 60)
    conversation = _start_turn(db, user, data)
    return list(_turn(db, user, conversation, data, stream=False))[-1]


@router.post("/chat/stream")
def chat_stream(data: ChatInput, user: User = Depends(current_user), db: Session = Depends(get_db)):
    rate_limit(f"chat:{user.id}", 30, 60)
    conversation_id, user_id = _start_turn(db, user, data).id, user.id

    def events():
        with SessionLocal() as session:  # its own session: it lives as long as the stream
            owner, conversation = session.get(User, user_id), session.get(Conversation, conversation_id)
            for event in _turn(session, owner, conversation, data, stream=True):
                yield sse(event)

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/conversations")
def conversations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Conversation).where(Conversation.user_id == user.id)
                      .order_by(Conversation.id.desc()).limit(30))
    return [{"id": c.id, "title": c.title} for c in rows]


@router.get("/conversations/{conversation_id}")
def conversation_messages(conversation_id: int, user: User = Depends(current_user),
                          db: Session = Depends(get_db)):
    conversation = db.get(Conversation, conversation_id)
    if not conversation or conversation.user_id != user.id:
        raise HTTPException(404, "Conversation not found")
    out = []
    for m in db.scalars(select(Message).where(Message.conversation_id == conversation_id)
                        .order_by(Message.id)):
        meta = dict(m.meta or {})
        if "draft" in meta:  # show the draft's current status, not the old one
            meta["draft"] = leave.serialize(db.get(LeaveRequest, meta["draft"]["id"]))
        out.append({"role": m.role, "content": m.content, "meta": meta})
    return out


def _document(d: Document) -> dict:
    return {"id": d.id, "title": d.title, "chunks": d.chunk_count, "category": d.category,
            "version": d.version}


@router.get("/categories")
def categories(user: User = Depends(current_user)):
    return CATEGORIES


@router.get("/documents")
def list_documents(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return [_document(d) for d in db.scalars(select(Document).where(Document.is_active)
                                             .order_by(Document.title))]


@router.get("/documents/{document_id}")
def read_document(document_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    d = db.get(Document, document_id)
    if not d or (not d.is_active and user.role != "hr"):
        raise HTTPException(404, "Document not found")
    return {**_document(d), "content": d.content.replace("\f", "\n\n")}


@router.post("/documents", status_code=201)
def upload_document(file: UploadFile = File(...), category: str = Form("General"),
                    hr: User = Depends(hr_documents_writable), db: Session = Depends(get_db)):
    name = Path(file.filename or "").name[:200]
    if Path(name).suffix.lower() not in {".md", ".txt", ".pdf"}:
        raise HTTPException(415, "Upload a .md, .txt or .pdf file")
    if category not in CATEGORIES:
        raise HTTPException(422, "Unknown category")
    raw = file.file.read(2_000_001)
    if len(raw) > 2_000_000:
        raise HTTPException(413, "File is larger than 2 MB")
    title = Path(name).stem.replace("_", " ").replace("-", " ").title()[:160]
    try:
        document = ingestion.add_document(db, title, name, extractor.extract(name, raw), category, hr.id)
    except llm.LLMError:
        db.rollback()
        raise HTTPException(503, "The AI provider is unavailable. Nothing was saved.")
    except ValueError as error:
        db.rollback()
        raise HTTPException(422, str(error))
    except Exception:
        db.rollback()
        raise HTTPException(422, "Could not process this file")
    leave.audit(db, hr.id, "document.uploaded", f"{title} v{document.version}")
    db.commit()
    return _document(document)


@router.post("/documents/reindex")
def reindex(hr: User = Depends(hr_documents_writable), db: Session = Depends(get_db)):
    rate_limit("reindex", 3, 60)
    try:
        count = ingestion.reindex_all(db)
    except llm.LLMError:
        db.rollback()
        raise HTTPException(503, "The AI provider is unavailable. Try again.")
    leave.audit(db, hr.id, "document.reindexed", f"{count} documents")
    db.commit()
    return {"documents": count}


@router.post("/documents/{document_id}/archive")
def archive_document(document_id: int, hr: User = Depends(hr_documents_writable), db: Session = Depends(get_db)):
    d = db.get(Document, document_id)
    if not d or not d.is_active:
        raise HTTPException(404, "Document not found")
    ingestion.archive(db, d)
    leave.audit(db, hr.id, "document.archived", f"{d.title} v{d.version}")
    db.commit()
    return {"archived": d.id}


@router.get("/hr/summary")
def hr_summary(hr: User = Depends(hr_only), db: Session = Depends(get_db)):
    by_department = db.execute(select(Department.name, func.count(Employee.id))
                               .join(Employee, Employee.department_id == Department.id)
                               .group_by(Department.name).order_by(Department.name)).all()
    by_status = dict(db.execute(select(LeaveRequest.status, func.count())
                                .where(LeaveRequest.status != "draft")
                                .group_by(LeaveRequest.status)).all())
    logs = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(10))
    return {"employees": sum(n for _, n in by_department),
            "departments": [{"name": n, "count": c} for n, c in by_department], "leave": by_status,
            "audit": [{"id": a.id, "action": a.action, "detail": a.detail,
                       "at": a.created_at.isoformat()} for a in logs]}


@router.get("/hr/leave")
def hr_queue(status: str = "pending", hr: User = Depends(hr_only), db: Session = Depends(get_db)):
    if status not in {"pending", "approved", "rejected"}:
        raise HTTPException(422, "Unknown status")
    rows = db.scalars(select(LeaveRequest).where(LeaveRequest.status == status)
                      .order_by(LeaveRequest.start_date).limit(100))
    return [leave.serialize(r) for r in rows]


@router.post("/hr/leave/{request_id}/decision")
def hr_decide(request_id: int, data: Decision, hr: User = Depends(hr_only), db: Session = Depends(get_db)):
    return leave.serialize(leave.decide(db, hr, request_id, data.decision, data.note))


@router.get("/executions")
def executions(user: User = Depends(current_user), db: Session = Depends(get_db)):
    query = select(AgentExecution, User).join(User, User.id == AgentExecution.user_id)
    if user.role != "hr":
        query = query.where(AgentExecution.user_id == user.id)
    rows = db.execute(query.order_by(AgentExecution.id.desc()).limit(100)).unique().all()
    return [{"id": x.id, "agent": x.agent, "status": x.status, "states": x.states, "tools": x.tools,
             "duration_ms": x.duration_ms, "tokens": x.tokens, "error": x.error,
             "model": x.model, "prompt_tokens": x.prompt_tokens, "completion_tokens": x.completion_tokens,
             # HR sees operations, not the text of other people's chats
             "result": x.result if x.user_id == user.id else "(private)",
             "user": u.employee.full_name, "at": x.created_at.isoformat()} for x, u in rows]


@router.get("/executions/summary")
def executions_summary(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Aggregate LLM/agent monitoring over the recorded executions.

    Employees see only their own runs; HR sees everyone's (same scoping as
    /executions, and no message text is included either way). Token totals
    count only runs that actually called a model; offline runs have no tokens.
    """
    scope = [] if user.role == "hr" else [AgentExecution.user_id == user.id]

    def grouped(column):
        return dict(db.execute(select(column, func.count()).where(*scope)
                               .group_by(column)).all())

    totals = db.execute(select(
        func.count(AgentExecution.id),
        func.coalesce(func.sum(AgentExecution.prompt_tokens), 0),
        func.coalesce(func.sum(AgentExecution.completion_tokens), 0),
        func.coalesce(func.sum(AgentExecution.tokens), 0),
        func.coalesce(func.avg(AgentExecution.duration_ms), 0),
        func.count(AgentExecution.model),
    ).where(*scope)).one()
    by_model = [{"model": model, "executions": count, "prompt_tokens": prompt or 0,
                 "completion_tokens": completion or 0, "tokens": tokens or 0}
                for model, count, prompt, completion, tokens in db.execute(
                    select(AgentExecution.model, func.count(),
                           func.sum(AgentExecution.prompt_tokens),
                           func.sum(AgentExecution.completion_tokens),
                           func.sum(AgentExecution.tokens))
                    .where(*scope, AgentExecution.model.is_not(None))
                    .group_by(AgentExecution.model)
                    .order_by(func.sum(AgentExecution.tokens).desc())).all()]
    return {"scope": "all" if user.role == "hr" else "own",
            "executions": totals[0],
            "executions_with_model": totals[5],
            "prompt_tokens": totals[1], "completion_tokens": totals[2],
            "total_tokens": totals[3],
            "avg_duration_ms": round(float(totals[4])),
            "by_status": grouped(AgentExecution.status),
            "by_agent": grouped(AgentExecution.agent),
            "by_model": by_model}
