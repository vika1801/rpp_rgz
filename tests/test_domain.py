from types import SimpleNamespace

import pytest

from app.domain import STATES, Fault, apply


def fresh():
    return SimpleNamespace(status="draft", document_count=0, lab_passed=None, expert_passed=None)


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("lab,expert", [(True, True), (False, False), (True, False), (False, True)])
def test_both_orders_and_all_results(reverse, lab, expert):
    item = fresh()
    apply(item, "submit", "applicant", {"document_count": 2})
    with pytest.raises(Fault) as caught:
        apply(item, "approve", "authority", {})
    assert caught.value.status == 422 and item.status == "review"
    apply(item, "return_draft", "authority", {})
    apply(item, "submit", "applicant", {"document_count": 3})
    apply(item, "approve", "authority", {})
    checks = [
        ("record_lab", "laboratory", {"lab_passed": lab}),
        ("record_expert", "expert", {"expert_passed": expert}),
    ]
    if reverse:
        checks.reverse()
    apply(item, *checks[0])
    assert item.status == "testing"
    with pytest.raises(Fault) as duplicate:
        apply(item, *checks[0])
    assert duplicate.value.status == 422
    apply(item, *checks[1])
    assert item.status == "decision"
    accept = lab and expert
    with pytest.raises(Fault):
        apply(item, "refuse" if accept else "approve", "authority", {})
    apply(item, "approve" if accept else "refuse", "authority", {})
    assert item.status == ("certified" if accept else "refused")
    assert not STATES[item.status].actions


def test_deadline_and_permissions():
    item = fresh()
    with pytest.raises(Fault) as denied:
        apply(item, "expire", "applicant", {})
    assert denied.value.status == 403 and item.status == "draft"
    apply(item, "expire", "system", {})
    assert item.status == "expired"
    with pytest.raises(Fault) as closed:
        apply(item, "expire", "system", {})
    assert closed.value.status == 409


def test_expiration_only_while_waiting():
    item = fresh()
    with pytest.raises(Fault) as empty:
        apply(item, "submit", "applicant", {"document_count": 0})
    assert empty.value.status == 422
    for status in ("review", "testing", "decision", "expired", "refused", "certified"):
        item.status = status
        with pytest.raises(Fault) as denied:
            apply(item, "expire", "system", {})
        assert denied.value.status == 409
        assert item.status == status
