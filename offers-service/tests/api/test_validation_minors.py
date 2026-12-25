"""Validación en frontera: menores aplazados del sprint 1 y mensajes en español."""

import pytest
from fastapi.testclient import TestClient


def _to_interview_payload(
    client: TestClient, offer_id: str, interview_at: object
) -> dict[str, object]:
    client.put(f"/api/offers/{offer_id}/application", json={"status": "sent"})
    r = client.put(
        f"/api/offers/{offer_id}/application",
        json={"status": "interview", "interview_at": interview_at},
    )
    return {"status": r.status_code, **r.json()}


@pytest.mark.parametrize("url", ["http://user:pw@a.com/", "https://user@a.com/x"])
def test_url_with_credentials_is_rejected(client: TestClient, url: str) -> None:
    r = client.post("/api/offers", json={"title": "x", "url": url})
    assert r.status_code == 400
    assert "usuario" in r.json()["error"]["details"][0]["message"]


@pytest.mark.parametrize("url", ["http:/a.com", "a.com", "http//a.com"])
def test_malformed_url_is_rejected_not_repaired(client: TestClient, url: str) -> None:
    assert client.post("/api/offers", json={"title": "x", "url": url}).status_code == 400


def test_numeric_timestamp_is_rejected(client: TestClient, offer_id: str) -> None:
    result = _to_interview_payload(client, offer_id, 4102444800)
    assert result["status"] == 400


def test_invalid_transition_message_hides_internal_values(
    client: TestClient, offer_id: str
) -> None:
    r = client.put(f"/api/offers/{offer_id}/application", json={"status": "offer_received"})
    message = r.json()["error"]["message"]
    assert r.status_code == 422
    assert "Guardada" in message and "Oferta recibida" in message
    assert "saved" not in message and "offer_received" not in message


def test_validation_details_are_in_spanish(client: TestClient) -> None:
    r = client.post("/api/offers", json={"titl": "x"})
    messages = {d["field"]: d["message"] for d in r.json()["error"]["details"]}
    assert messages == {"body.title": "Campo obligatorio", "body.titl": "Campo no permitido"}


def test_custom_validation_message_loses_english_prefix(client: TestClient) -> None:
    r = client.post("/api/skills", json={"name": "Python", "level": 1.5})
    message = r.json()["error"]["details"][0]["message"]
    assert not message.startswith("Value error")
    assert "entero" in message


def test_unknown_validation_type_has_spanish_fallback(client: TestClient) -> None:
    r = client.post("/api/skills", json={"name": "Python", "level": 7})
    assert r.json()["error"]["details"][0]["message"] == "Debe ser uno de: 1, 2 o 3"


def test_numeric_text_timestamp_is_rejected(client: TestClient, offer_id: str) -> None:
    result = _to_interview_payload(client, offer_id, "4102444800")
    assert result["status"] == 400


def test_url_with_surrounding_spaces_is_trimmed(client: TestClient) -> None:
    r = client.post("/api/offers", json={"title": "x", "url": "  https://a.com/  "})
    assert r.status_code == 201
    assert r.json()["data"]["url"] == "https://a.com/"
