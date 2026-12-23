from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.repositories.applications import SqliteApplicationRepository

Put = Callable[[dict[str, Any]], Any]
FUTURE = "2099-01-14T10:00:00+01:00"


@pytest.fixture
def put(client: TestClient, offer_id: str) -> Put:
    return lambda body: client.put(f"/api/offers/{offer_id}/application", json=body)


def test_full_happy_path(put: Put) -> None:
    assert put({"status": "sent"}).status_code == 200
    r = put({"status": "interview", "interview_at": FUTURE})
    assert r.status_code == 200
    assert r.json()["data"]["interview_at"] == "2099-01-14T09:00:00+00:00"
    r = put({"status": "offer_received"})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["status"] == "offer_received"
    assert [h["status"] for h in data["history"]] == [
        "saved",
        "sent",
        "interview",
        "offer_received",
    ]


def test_detail_shows_new_status(client: TestClient, offer_id: str, put: Put) -> None:
    put({"status": "sent"})
    assert client.get(f"/api/offers/{offer_id}").json()["data"]["application"]["status"] == "sent"
    assert client.get("/api/offers").json()["data"][0]["status"] == "sent"


@pytest.mark.parametrize(
    "steps",
    [
        [{"status": "interview", "interview_at": FUTURE}],
        [{"status": "saved"}],
        [{"status": "rejected"}, {"status": "sent"}],
        [{"status": "sent"}, {"status": "sent"}],
    ],
)
def test_forbidden_transition_is_422(put: Put, steps: list[dict[str, Any]]) -> None:
    *before, last = steps
    for step in before:
        assert put(step).status_code == 200
    r = put(last)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "INVALID_TRANSITION"


def test_interview_needs_date(put: Put) -> None:
    put({"status": "sent"})
    r = put({"status": "interview"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "INTERVIEW_DATE_REQUIRED"


def test_interview_date_in_past_is_422(put: Put) -> None:
    put({"status": "sent"})
    r = put({"status": "interview", "interview_at": "2020-01-01T10:00:00+00:00"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "INTERVIEW_DATE_IN_PAST"


def test_naive_date_is_400(put: Put) -> None:
    put({"status": "sent"})
    r = put({"status": "interview", "interview_at": "2099-01-14T10:00:00"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_date_with_other_status_is_400(put: Put) -> None:
    assert put({"status": "sent", "interview_at": FUTURE}).status_code == 400


@pytest.mark.parametrize("body", [{"status": "hired"}, {}, {"status": "sent", "x": 1}])
def test_invalid_body_is_400(put: Put, body: dict[str, Any]) -> None:
    assert put(body).status_code == 400


def test_reschedule_interview(put: Put) -> None:
    put({"status": "sent"})
    put({"status": "interview", "interview_at": FUTURE})
    r = put({"status": "interview", "interview_at": "2099-02-01T12:00:00+00:00"})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["interview_at"] == "2099-02-01T12:00:00+00:00"
    assert [h["status"] for h in data["history"]][-2:] == ["interview", "interview"]


def test_leaving_interview_keeps_last_date(put: Put) -> None:
    put({"status": "sent"})
    put({"status": "interview", "interview_at": FUTURE})
    assert put({"status": "rejected"}).json()["data"]["interview_at"] == "2099-01-14T09:00:00+00:00"


def test_unknown_offer_is_404(client: TestClient) -> None:
    r = client.put(
        "/api/offers/00000000-0000-4000-8000-000000000000/application", json={"status": "sent"}
    )
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "OFFER_NOT_FOUND"


def test_change_is_atomic(
    client: TestClient, offer_id: str, put: Put, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(*_: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(SqliteApplicationRepository, "add_history", fail)
    assert put({"status": "sent"}).status_code == 500
    monkeypatch.undo()
    assert client.get(f"/api/offers/{offer_id}").json()["data"]["application"]["status"] == "saved"


def test_date_overflowing_utc_is_400(put: Put) -> None:
    put({"status": "sent"})
    r = put({"status": "interview", "interview_at": "9999-12-31T23:00:00-05:00"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
