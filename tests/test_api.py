from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import BASE, app

client = TestClient(app)


def headers(role):
    return {"X-Role": role, "X-Actor": "Test Actor"}


@pytest.fixture
def item():
    payload = {
    "applicant_name": "Заявитель",
    "product_name": "Насос",
    "manufacturer": str(uuid4()),
    "batch_number": "A-21",
    }
    response = client.post(BASE, json=payload, headers=headers("applicant"))
    assert response.status_code == 201, response.text
    return response.json()


def act(item, name, role, **fields):
    return client.post(f"{BASE}/{item['id']}/actions/{name}", headers=headers(role), json=fields)


def review(item, count=3):
    assert act(item, "submit", "applicant", document_count=count).status_code == 200


def start_testing(item):
    review(item)
    assert act(item, "approve", "authority").status_code == 200


def history(item):
    return client.get(f"{BASE}/{item['id']}/history").json()


def test_create_and_history(item):
    assert item["status"] == "draft" and item["number"].startswith("CERT-")
    assert client.get(f"{BASE}/{item['id']}").json() == item
    (first,) = history(item)
    assert (first["action"], first["from_status"], first["to_status"]) == ("create", None, "draft")


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "ok"}


def test_invalid_action_and_role(item):
    for response, status in [
        (act(item, "approve", "authority"), 409),
        (act(item, "submit", "expert", document_count=3), 403),
        (act(item, "submit", "applicant", document_count=0), 422),
    ]:
        assert response.status_code == status
        assert set(response.json()) == {"error", "detail"}
    assert len(history(item)) == 1


def test_rework_and_actions(item):
    review(item, 2)
    assert act(item, "approve", "authority").status_code == 422
    path = f"{BASE}/{item['id']}/actions"
    assert set(client.get(path, headers=headers("authority")).json()) == {"return_draft", "approve"}
    assert (
        act(item, "return_draft", "authority", comment="Дополнить комплект").json()["status"]
        == "draft"
    )
    review(item)
    assert act(item, "return_draft", "authority").status_code == 422
    assert act(item, "approve", "authority").json()["status"] == "testing"


@pytest.mark.parametrize(
    "lab,expert,action,end",
    [
        (True, True, "approve", "certified"),
        (False, True, "refuse", "refused"),
        (True, False, "refuse", "refused"),
    ],
)
def test_parallel_decision(item, lab, expert, action, end):
    start_testing(item)
    assert act(item, "record_expert", "expert", expert_passed=expert).json()["status"] == "testing"
    assert act(item, "record_expert", "expert", expert_passed=expert).status_code == 422
    assert act(item, "record_lab", "laboratory", lab_passed=lab).json()["status"] == "decision"
    wrong = "refuse" if action == "approve" else "approve"
    assert act(item, wrong, "authority").status_code == 422
    assert act(item, action, "authority").json()["status"] == end
    assert act(item, action, "authority").status_code == 409
    assert len(history(item)) == 6


def test_simultaneous_results(item):
    start_testing(item)
    with ThreadPoolExecutor(max_workers=2) as pool:
        lab = pool.submit(act, item, "record_lab", "laboratory", lab_passed=True)
        expert = pool.submit(act, item, "record_expert", "expert", expert_passed=False)
        assert {lab.result().json()["status"], expert.result().json()["status"]} == {
            "testing",
            "decision",
        }
    assert history(item)[-1]["to_status"] == "decision"


def test_timer(item):
    assert act(item, "expire", "system").json()["status"] == "expired"
    assert act(item, "expire", "system").status_code == 409


def test_single_deadline(item):
    start_testing(item)
    act(item, "record_lab", "laboratory", lab_passed=True)
    act(item, "record_expert", "expert", expert_passed=True)
    assert act(item, "expire", "system").status_code == 409
    assert history(item)[-1]["to_status"] == "decision"


def test_filter_and_validation(item):
    params = [
        ("manufacturer", item["manufacturer"]),
        ("status", "review"),
        ("status", "draft"),
        ("created_from", item["created_at"]),
        ("created_to", item["created_at"]),
    ]
    assert client.get(BASE, params=params).json() == {"items": [item], "total": 1}
    assert client.get(BASE, params=params + [("offset", "1")]).json()["items"] == []
    for response in (client.get(BASE, params={"limit": 101}), client.post(BASE, json={})):
        assert response.status_code == 422 and set(response.json()) == {"error", "detail"}
    assert client.get(f"{BASE}/{uuid4()}").status_code == 404
