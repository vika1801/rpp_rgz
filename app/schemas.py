from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Status = Literal["draft", "review", "testing", "decision", "certified", "refused", "expired"]
Role = Literal["applicant", "authority", "laboratory", "expert", "system"]


class Data(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)


class NewApplication(Data):
    applicant_name: Label
    product_name: Label
    manufacturer: Label
    batch_number: Label


class ApplicationOut(NewApplication):
    id: UUID
    number: str
    status: Status
    created_at: datetime
    updated_at: datetime
    document_count: int
    lab_passed: bool | None
    expert_passed: bool | None


class Changes(Data):
    comment: str | None = Field(default=None, max_length=2000)
    document_count: int | None = Field(default=None, strict=True, ge=1, le=2147483647)
    lab_passed: bool | None = Field(default=None, strict=True)
    expert_passed: bool | None = Field(default=None, strict=True)


class Page(Data):
    items: list[ApplicationOut]
    total: int


class Entry(Data):
    id: int
    application_id: UUID
    action: str
    from_status: Status | None
    to_status: Status
    actor_role: Role
    actor: str
    comment: str | None
    occurred_at: datetime


class Health(Data):
    status: str
    db: str


class Error(Data):
    error: str
    detail: str
