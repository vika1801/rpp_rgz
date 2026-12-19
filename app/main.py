from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import Depends, FastAPI, Header, Query
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.exceptions import HTTPException

from app.db import Application, History, now, session
from app.domain import STATES, Fault, apply
from app.schemas import (
    ApplicationOut,
    Changes,
    Entry,
    Error,
    Health,
    Label,
    NewApplication,
    Page,
    Role,
    Status,
)

app = FastAPI(
    title="Сертификация продукции",
    version="1.0",
    responses={s: {"model": Error} for s in (403, 404, 409, 422, 503)},
)
BASE = "/api/v1/certification-requests"
DB = Annotated[Session, Depends(session)]
Actor = Annotated[Label, Header(alias="X-Actor")]
ActorRole = Annotated[Role, Header(alias="X-Role")]


def error(status, code, detail):
    return JSONResponse({"error": code, "detail": detail}, status_code=status)


@app.exception_handler(Fault)
def business_error(request, exc):
    return error(exc.status, exc.code, exc.detail)


@app.exception_handler(RequestValidationError)
def invalid_input(request, exc):
    details = [".".join(map(str, e["loc"])) + " — " + e["msg"] for e in exc.errors()]
    return error(422, "invalid_input", " / ".join(details))


@app.exception_handler(HTTPException)
def http_error(request, exc):
    return error(exc.status_code, "http_error", str(exc.detail))


@app.exception_handler(SQLAlchemyError)
def db_error(request, exc):
    return error(503, "database_error", "Операция с базой данных недоступна.")


@app.exception_handler(Exception)
def unexpected_error(request, exc):
    return error(500, "internal_error", "Внутренняя ошибка приложения.")


def get_item(db, id, lock=False):
    query = select(Application).where(Application.id == id)
    item = db.scalar(query.with_for_update() if lock else query)
    if item is None:
        raise Fault(404, "not_found", "Заявка не найдена.")
    return item


def log(db, item, action, previous, role, actor, comment=None):
    db.add(
        History(
            application_id=item.id,
            action=action,
            from_status=previous,
            to_status=item.status,
            actor_role=role,
            actor=actor,
            comment=comment,
        )
    )


@app.post(BASE, response_model=ApplicationOut, status_code=201)
def create(data: NewApplication, role: ActorRole, actor: Actor, db: DB):
    if role != "applicant":
        raise Fault(403, "forbidden", "Заявку создаёт заявитель.")
    with db.begin():
        seq = db.scalar(text("SELECT nextval('application_number')"))
        item = Application(**data.model_dump(), number=f"CERT-{seq:07d}")
        db.add(item)
        db.flush()
        log(db, item, "create", None, role, actor)
        result = ApplicationOut.model_validate(item)
    return result


@app.get(BASE, response_model=Page)
def listing(
    db: DB,
    status: Annotated[list[Status] | None, Query()] = None,
    created_from: datetime | None = None,
    created_to: datetime | None = None,
    manufacturer: Label | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    filters = []
    for stamp in (created_from, created_to):
        if stamp is not None and stamp.utcoffset() is None:
            raise Fault(422, "invalid_range", "Укажите часовой пояс в дате.")
    if created_from and created_to and created_from > created_to:
        raise Fault(422, "invalid_range", "Начало периода позже окончания.")
    if status:
        filters.append(Application.status.in_(status))
    if manufacturer:
        filters.append(Application.manufacturer == manufacturer)
    if created_from:
        filters.append(Application.created_at >= created_from)
    if created_to:
        filters.append(Application.created_at <= created_to)
    total = db.scalar(select(func.count()).select_from(Application).where(*filters))
    items = db.scalars(
        select(Application)
        .where(*filters)
        .order_by(Application.created_at.desc(), Application.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return Page(items=items, total=total)


@app.get(BASE + "/{id}", response_model=ApplicationOut)
def get(id: UUID, db: DB):
    return get_item(db, id)


@app.get(BASE + "/{id}/actions", response_model=list[str])
def actions(id: UUID, role: ActorRole, db: DB):
    state = STATES[get_item(db, id).status]
    return [name for name, allowed in state.actions.items() if allowed == role]


@app.post(BASE + "/{id}/actions/{action}", response_model=ApplicationOut)
def perform(id: UUID, action: str, data: Changes, role: ActorRole, actor: Actor, db: DB):
    with db.begin():
        item = get_item(db, id, lock=True)
        fields = data.model_dump(exclude_unset=True, exclude={"comment"})
        if None in fields.values():
            raise Fault(422, "invalid_input", "Значение изменяемого поля не может быть null.")
        previous = item.status
        apply(item, action, role, fields)
        item.updated_at = now()
        log(db, item, action, previous, role, actor, data.comment)
        result = ApplicationOut.model_validate(item)
    return result


@app.get(BASE + "/{id}/history", response_model=list[Entry])
def history(id: UUID, db: DB):
    get_item(db, id)
    return db.scalars(
        select(History).where(History.application_id == id).order_by(History.id)
    ).all()


@app.get("/health", response_model=Health)
def health(db: DB):
    db.execute(text("SELECT 1"))
    return Health(status="ok", db="ok")
