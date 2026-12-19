import os
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    URL,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.domain import STATES


def now():
    return datetime.now(UTC)


engine = create_engine(
    URL.create(
        "postgresql+psycopg",
        username=os.getenv("POSTGRES_USER", "cert"),
        password=os.environ["POSTGRES_PASSWORD"],
        host=os.getenv("POSTGRES_HOST", "db"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "cert"),
    ),
    pool_pre_ping=True,
    connect_args={"connect_timeout": 3, "options": "-c timezone=UTC"},
)


def session():
    with Session(engine) as db:
        yield db


class Base(DeclarativeBase):
    pass


class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint("status IN (" + ", ".join(repr(s) for s in STATES) + ")"),
        CheckConstraint("document_count >= 0"),
    )
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    number: Mapped[str] = mapped_column(String(40), unique=True)
    status: Mapped[str] = mapped_column(String(16), index=True, default="draft")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    applicant_name: Mapped[str] = mapped_column(String(160))
    product_name: Mapped[str] = mapped_column(String(160))
    manufacturer: Mapped[str] = mapped_column(String(160))
    batch_number: Mapped[str] = mapped_column(String(160))
    document_count: Mapped[int] = mapped_column(default=0)
    lab_passed: Mapped[bool | None]
    expert_passed: Mapped[bool | None]


class History(Base):
    __tablename__ = "history"
    id: Mapped[int] = mapped_column(primary_key=True)
    application_id: Mapped[UUID] = mapped_column(ForeignKey("applications.id"), index=True)
    action: Mapped[str] = mapped_column(String(32))
    from_status: Mapped[str | None] = mapped_column(String(16))
    to_status: Mapped[str] = mapped_column(String(16))
    actor_role: Mapped[str] = mapped_column(String(32))
    actor: Mapped[str] = mapped_column(String(160))
    comment: Mapped[str | None] = mapped_column(Text)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
