from typing import ClassVar


class Fault(Exception):
    def __init__(self, status, code, detail):
        self.status = status
        self.code = code
        self.detail = detail
        super().__init__(detail)


def require(ok, detail):
    if not ok:
        raise Fault(422, "condition_failed", detail)


class State:
    actions: ClassVar[dict[str, str]] = {}


class Draft(State):
    actions: ClassVar[dict[str, str]] = {"submit": "applicant", "expire": "system"}

    def submit(self, item, fields):
        require(set(fields) == {"document_count"}, "Укажите число документов.")
        require(fields["document_count"] >= 1, "Нужен хотя бы один документ.")
        item.document_count = fields["document_count"]
        item.status = "review"

    def expire(self, item, fields):
        item.status = "expired"


class Review(State):
    actions: ClassVar[dict[str, str]] = {"return_draft": "authority", "approve": "authority"}

    def return_draft(self, item, fields):
        require(item.document_count < 3, "Комплект уже содержит три документа.")
        item.status = "draft"

    def approve(self, item, fields):
        require(item.document_count >= 3, "Для проверки нужны минимум три документа.")
        item.status = "testing"


class Testing(State):
    actions: ClassVar[dict[str, str]] = {"record_lab": "laboratory", "record_expert": "expert"}

    def record_lab(self, item, fields):
        self.record(item, fields, "lab_passed")

    def record_expert(self, item, fields):
        self.record(item, fields, "expert_passed")

    def record(self, item, fields, field):
        require(set(fields) == {field}, "Передайте результат соответствующей проверки.")
        require(getattr(item, field) is None, "Заключение этой ветви уже зарегистрировано.")
        setattr(item, field, fields[field])
        if item.lab_passed is not None and item.expert_passed is not None:
            item.status = "decision"


class Decision(State):
    actions: ClassVar[dict[str, str]] = {"approve": "authority", "refuse": "authority"}

    def approve(self, item, fields):
        require(item.lab_passed and item.expert_passed, "Нужны два положительных заключения.")
        item.status = "certified"

    def refuse(self, item, fields):
        require(
            item.lab_passed is False or item.expert_passed is False,
            "Для отказа нужно отрицательное заключение.",
        )
        item.status = "refused"


class Certified(State):
    pass


class Refused(State):
    pass


class Expired(State):
    pass


STATES = {
    "draft": Draft(),
    "review": Review(),
    "testing": Testing(),
    "decision": Decision(),
    "certified": Certified(),
    "refused": Refused(),
    "expired": Expired(),
}


def apply(item, action, role, fields):
    state = STATES[item.status]
    if action not in state.actions:
        raise Fault(409, "invalid_action", "Действие недоступно в этом состоянии.")
    if state.actions[action] != role:
        raise Fault(403, "forbidden", "У роли нет права на это действие.")
    if action not in {"submit", "record_lab", "record_expert"}:
        require(not fields, "Это действие принимает только комментарий.")
    getattr(state, action)(item, fields)
