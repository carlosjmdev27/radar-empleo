import uuid

import pytest
from fastapi.testclient import TestClient

from app.repositories.skills import SqliteSkillRepository


def test_create_and_list_skill(client: TestClient) -> None:
    r = client.post("/api/skills", json={"name": " NodeJS ", "level": 2})
    assert r.status_code == 201
    assert r.json()["data"]["name"] == "node.js"
    assert r.json()["data"]["level"] == 2
    skills = client.get("/api/skills").json()["data"]
    assert [s["name"] for s in skills] == ["node.js"]


def test_duplicate_after_normalization_is_422(client: TestClient) -> None:
    client.post("/api/skills", json={"name": "Node", "level": 2})
    r = client.post("/api/skills", json={"name": "node.js", "level": 1})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "SKILL_ALREADY_EXISTS"


@pytest.mark.parametrize(
    "body",
    [
        {"name": "x", "level": 4},
        {"name": "x", "level": "2"},
        {"name": "   ", "level": 1},
        {"name": "x" * 51, "level": 1},
        {"name": "x", "level": 1, "extra": 1},
        {"level": 1},
    ],
)
def test_invalid_skill_is_400(client: TestClient, body: dict[str, object]) -> None:
    r = client.post("/api/skills", json=body)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_update_and_delete_skill(client: TestClient) -> None:
    skill_id = client.post("/api/skills", json={"name": "Python", "level": 1}).json()["data"]["id"]
    r = client.patch(f"/api/skills/{skill_id}", json={"level": 3})
    assert r.status_code == 200
    assert r.json()["data"] == {"id": skill_id, "name": "python", "level": 3}
    assert client.delete(f"/api/skills/{skill_id}").status_code == 204
    assert client.get("/api/skills").json()["data"] == []


def test_rename_to_existing_name_is_422(client: TestClient) -> None:
    client.post("/api/skills", json={"name": "Python", "level": 1})
    sql_id = client.post("/api/skills", json={"name": "SQL", "level": 1}).json()["data"]["id"]
    r = client.patch(f"/api/skills/{sql_id}", json={"name": "python"})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "SKILL_ALREADY_EXISTS"


def test_empty_update_is_400(client: TestClient) -> None:
    skill_id = client.post("/api/skills", json={"name": "Python", "level": 1}).json()["data"]["id"]
    assert client.patch(f"/api/skills/{skill_id}", json={}).status_code == 400


def test_unknown_skill_is_404(client: TestClient) -> None:
    r = client.patch(f"/api/skills/{uuid.uuid4()}", json={"level": 2})
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "SKILL_NOT_FOUND"
    assert client.delete(f"/api/skills/{uuid.uuid4()}").status_code == 404


def test_non_uuid_id_is_400(client: TestClient) -> None:
    r = client.delete("/api/skills/abc")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("name", ["\u00a8", "\u0301", "\u0000", "\u200b"])
def test_name_empty_after_normalization_is_400(client: TestClient, name: str) -> None:
    r = client.post("/api/skills", json={"name": name, "level": 1})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


def test_name_too_long_after_normalization_is_400(client: TestClient) -> None:
    r = client.post("/api/skills", json={"name": "\ufdfa" * 50, "level": 1})
    assert r.status_code == 400


def test_compatibility_characters_are_duplicates(client: TestClient) -> None:
    client.post("/api/skills", json={"name": "python", "level": 1})
    r = client.post("/api/skills", json={"name": "\u2119ython", "level": 1})
    assert r.status_code == 422


def test_inner_newline_is_collapsed(client: TestClient) -> None:
    r = client.post("/api/skills", json={"name": "node\njs", "level": 1})
    assert r.json()["data"]["name"] == "node.js"


@pytest.mark.parametrize("level", [True, 2.0])
def test_level_must_be_integer(client: TestClient, level: object) -> None:
    assert client.post("/api/skills", json={"name": "x", "level": level}).status_code == 400


@pytest.mark.parametrize("body", [{"level": None}, {"name": None, "level": None}])
def test_patch_with_nulls_is_400(client: TestClient, body: dict[str, object]) -> None:
    skill_id = client.post("/api/skills", json={"name": "Python", "level": 1}).json()["data"]["id"]
    assert client.patch(f"/api/skills/{skill_id}", json=body).status_code == 400


def test_duplicate_race_is_422_not_500(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    client.post("/api/skills", json={"name": "docker", "level": 1})
    # Simula que otra petición insertó el mismo nombre entre la comprobación y la escritura.
    monkeypatch.setattr(SqliteSkillRepository, "get_by_name", lambda *_: None)
    r = client.post("/api/skills", json={"name": "docker", "level": 2})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "SKILL_ALREADY_EXISTS"
