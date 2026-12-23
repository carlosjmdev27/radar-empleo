import sqlite3
import uuid

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.repositories.applications import SqliteApplicationRepository


def _create(client: TestClient, **fields: object) -> dict[str, object]:
    body: dict[str, object] = {"title": "Junior", "company": "Acme", "description": "Python"}
    body.update(fields)
    r = client.post("/api/offers", json=body)
    assert r.status_code == 201, r.text
    data: dict[str, object] = r.json()["data"]
    return data


def test_create_offer_starts_as_saved(client: TestClient) -> None:
    offer = _create(client, url="https://acme.example/jobs/1")
    assert offer["title"] == "Junior"
    assert offer["url"] == "https://acme.example/jobs/1"
    detail = client.get(f"/api/offers/{offer['id']}").json()["data"]
    assert detail["application"]["status"] == "saved"
    assert [h["status"] for h in detail["application"]["history"]] == ["saved"]


def test_defaults_for_optional_fields(client: TestClient) -> None:
    r = client.post("/api/offers", json={"title": "  Backend  "})
    data = r.json()["data"]
    assert (data["title"], data["company"], data["url"], data["description"]) == (
        "Backend",
        "",
        None,
        "",
    )


def test_list_offers_newest_first(client: TestClient) -> None:
    first = _create(client, title="Primera")
    second = _create(client, title="Segunda")
    items = client.get("/api/offers").json()["data"]
    assert [i["id"] for i in items] == [second["id"], first["id"]]
    assert set(items[0]) >= {"id", "title", "company", "status", "created_at"}
    assert items[0]["status"] == "saved"


def test_edit_offer(client: TestClient) -> None:
    offer = _create(client)
    r = client.patch(f"/api/offers/{offer['id']}", json={"title": "Senior", "url": None})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["title"] == "Senior"
    assert data["company"] == "Acme"
    assert data["updated_at"] >= str(offer["updated_at"])


def test_delete_offer(client: TestClient) -> None:
    offer = _create(client)
    assert client.delete(f"/api/offers/{offer['id']}").status_code == 204
    r = client.get(f"/api/offers/{offer['id']}")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "OFFER_NOT_FOUND"


def test_unknown_offer_is_404(client: TestClient) -> None:
    unknown = uuid.uuid4()
    assert client.patch(f"/api/offers/{unknown}", json={"title": "x"}).status_code == 404
    assert client.delete(f"/api/offers/{unknown}").status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"title": ""},
        {"title": "   "},
        {"title": "x" * 201},
        {"title": "x", "url": "ftp://a.example"},
        {"title": "x", "url": "no es una url"},
        {"title": "x", "description": "d" * 20_001},
        {"title": "x", "salary": 1},
        {},
    ],
)
def test_invalid_offer_is_400(client: TestClient, body: dict[str, object]) -> None:
    r = client.post("/api/offers", json=body)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize("body", [{}, {"title": None}, {"title": ""}])
def test_invalid_patch_is_400(client: TestClient, body: dict[str, object]) -> None:
    offer = _create(client)
    assert client.patch(f"/api/offers/{offer['id']}", json=body).status_code == 400


def test_delete_cascades(client: TestClient, settings: Settings) -> None:
    offer = _create(client)
    client.delete(f"/api/offers/{offer['id']}")
    conn = sqlite3.connect(settings.db_path)
    for table in ("applications", "status_history"):
        assert conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 0  # noqa: S608
    conn.close()


def test_create_is_atomic(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*_: object) -> None:
        raise RuntimeError("boom")

    monkeypatch.setattr(SqliteApplicationRepository, "add_history", fail)
    r = client.post("/api/offers", json={"title": "x"})
    assert r.status_code == 500
    monkeypatch.undo()
    assert client.get("/api/offers").json()["data"] == []


@pytest.mark.parametrize(
    "url",
    [
        "http://a.com/" + " a" * 240,
        "http://a.com/" + "\u00e9" * 240,
        "http://" + "a" * 489 + ".com",
    ],
)
def test_url_limit_applies_to_stored_value(client: TestClient, url: str) -> None:
    r = client.post("/api/offers", json={"title": "x", "url": url})
    assert r.status_code == 400


def test_stored_url_can_be_sent_again(client: TestClient) -> None:
    offer = _create(client, url="http://a.com/" + "\u00e9" * 40)
    r = client.patch(f"/api/offers/{offer['id']}", json={"url": offer["url"]})
    assert r.status_code == 200
    assert r.json()["data"]["url"] == offer["url"]


@pytest.mark.parametrize("title", ["\u0000", "\u0000abc"])
def test_nul_character_is_400(client: TestClient, title: str) -> None:
    assert client.post("/api/offers", json={"title": title}).status_code == 400
    offer = _create(client)
    assert client.patch(f"/api/offers/{offer['id']}", json={"title": title}).status_code == 400


def test_list_tolerates_offer_created_between_reads(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _create(client)
    # Simula que los estados se leyeron justo antes de que otra petición creara la oferta.
    # raising=False: tras el arreglo el listado ya no usa una lectura separada de estados.
    monkeypatch.setattr(
        SqliteApplicationRepository, "status_by_offer", lambda *_: {}, raising=False
    )
    assert client.get("/api/offers").status_code == 200
