import uuid

import pytest
from fastapi.testclient import TestClient

from app.repositories.requirements import SqliteRequirementRepository


def _requirements(client: TestClient, offer_id: str) -> list[dict[str, str]]:
    reqs: list[dict[str, str]] = client.get(f"/api/offers/{offer_id}").json()["data"][
        "requirements"
    ]
    return reqs


def test_analysis_extracts_by_rules(client: TestClient, offer_id: str) -> None:
    r = client.post(f"/api/offers/{offer_id}/analysis")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["source"] == "rules"
    assert {(q["name"], q["kind"], q["source"]) for q in data["requirements"]} == {
        ("python", "required", "rules"),
        ("sql", "required", "rules"),
        ("react", "desirable", "rules"),
    }


def test_detail_lists_requirements_required_first(client: TestClient, offer_id: str) -> None:
    client.post(f"/api/offers/{offer_id}/analysis")
    assert [q["name"] for q in _requirements(client, offer_id)] == ["python", "sql", "react"]


def test_new_offer_has_no_requirements(client: TestClient, offer_id: str) -> None:
    assert _requirements(client, offer_id) == []


def test_reanalysis_keeps_manual_and_does_not_duplicate(client: TestClient, offer_id: str) -> None:
    r = client.post(
        f"/api/offers/{offer_id}/requirements", json={"name": "Scrum", "kind": "required"}
    )
    assert r.status_code == 201
    assert r.json()["data"]["source"] == "manual"
    client.post(f"/api/offers/{offer_id}/analysis")
    client.post(f"/api/offers/{offer_id}/analysis")
    reqs = {q["name"]: q["source"] for q in _requirements(client, offer_id)}
    assert reqs == {"python": "rules", "sql": "rules", "react": "rules", "scrum": "manual"}


def test_reanalysis_replaces_automatic_ones(client: TestClient, offer_id: str) -> None:
    client.post(f"/api/offers/{offer_id}/analysis")
    client.patch(f"/api/offers/{offer_id}", json={"description": "Solo Docker"})
    client.post(f"/api/offers/{offer_id}/analysis")
    assert [q["name"] for q in _requirements(client, offer_id)] == ["docker"]


def test_manual_correction_changes_kind(client: TestClient, offer_id: str) -> None:
    client.post(f"/api/offers/{offer_id}/analysis")
    r = client.post(
        f"/api/offers/{offer_id}/requirements", json={"name": "React", "kind": "required"}
    )
    assert r.status_code == 201
    react = [q for q in _requirements(client, offer_id) if q["name"] == "react"]
    assert [(q["kind"], q["source"]) for q in react] == [("required", "manual")]


def test_manual_survives_reanalysis_even_if_rules_find_it(
    client: TestClient, offer_id: str
) -> None:
    client.post(f"/api/offers/{offer_id}/requirements", json={"name": "react", "kind": "required"})
    client.post(f"/api/offers/{offer_id}/analysis")
    react = [q for q in _requirements(client, offer_id) if q["name"] == "react"]
    assert [(q["kind"], q["source"]) for q in react] == [("required", "manual")]


def test_duplicate_manual_is_422(client: TestClient, offer_id: str) -> None:
    body = {"name": "Scrum", "kind": "required"}
    client.post(f"/api/offers/{offer_id}/requirements", json=body)
    r = client.post(f"/api/offers/{offer_id}/requirements", json=body)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "REQUIREMENT_ALREADY_EXISTS"


@pytest.mark.parametrize(
    "body", [{"name": "x", "kind": "maybe"}, {"name": "", "kind": "required"}, {"name": "x"}]
)
def test_invalid_manual_is_400(client: TestClient, offer_id: str, body: dict[str, str]) -> None:
    assert client.post(f"/api/offers/{offer_id}/requirements", json=body).status_code == 400


def test_remove_requirement(client: TestClient, offer_id: str) -> None:
    client.post(f"/api/offers/{offer_id}/analysis")
    req_id = _requirements(client, offer_id)[0]["id"]
    assert client.delete(f"/api/offers/{offer_id}/requirements/{req_id}").status_code == 204
    assert len(_requirements(client, offer_id)) == 2


def test_requirement_from_other_offer_is_404(client: TestClient, offer_id: str) -> None:
    client.post(f"/api/offers/{offer_id}/analysis")
    req_id = _requirements(client, offer_id)[0]["id"]
    other = client.post("/api/offers", json={"title": "Otra"}).json()["data"]["id"]
    r = client.delete(f"/api/offers/{other}/requirements/{req_id}")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "REQUIREMENT_NOT_FOUND"


def test_unknown_offer_is_404(client: TestClient) -> None:
    unknown = uuid.uuid4()
    assert client.post(f"/api/offers/{unknown}/analysis").status_code == 404
    r = client.post(f"/api/offers/{unknown}/requirements", json={"name": "x", "kind": "required"})
    assert r.json()["error"]["code"] == "OFFER_NOT_FOUND"


def test_analysis_is_atomic(
    client: TestClient, offer_id: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    client.post(f"/api/offers/{offer_id}/analysis")
    before = _requirements(client, offer_id)
    calls = {"n": 0}
    original = SqliteRequirementRepository.insert

    def fail_on_second(self: SqliteRequirementRepository, record: object) -> None:
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("boom")
        original(self, record)  # type: ignore[arg-type]

    monkeypatch.setattr(SqliteRequirementRepository, "insert", fail_on_second)
    assert client.post(f"/api/offers/{offer_id}/analysis").status_code == 500
    monkeypatch.undo()
    assert _requirements(client, offer_id) == before
