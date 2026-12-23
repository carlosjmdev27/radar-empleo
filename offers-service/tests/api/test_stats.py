from fastapi.testclient import TestClient

EMPTY_STATUSES = {"saved": 0, "sent": 0, "interview": 0, "offer_received": 0, "rejected": 0}


def _offer(client: TestClient, description: str) -> str:
    oid: str = client.post("/api/offers", json={"title": "x", "description": description}).json()[
        "data"
    ]["id"]
    client.post(f"/api/offers/{oid}/analysis")
    return oid


def test_stats(client: TestClient) -> None:
    client.post("/api/skills", json={"name": "Python", "level": 2})
    for description in ["Python y Docker", "Docker y Scrum", "Docker"]:
        _offer(client, description)
    data = client.get("/api/stats").json()["data"]
    assert data["missing_requirements"] == [
        {"name": "docker", "offers": 3},
        {"name": "scrum", "offers": 1},
    ]
    assert data["applications_by_status"] == {**EMPTY_STATUSES, "saved": 3}


def test_status_counts_follow_changes(client: TestClient) -> None:
    oid = _offer(client, "")
    _offer(client, "")
    client.put(f"/api/offers/{oid}/application", json={"status": "sent"})
    counts = client.get("/api/stats").json()["data"]["applications_by_status"]
    assert counts == {**EMPTY_STATUSES, "saved": 1, "sent": 1}


def test_missing_requirements_limited_to_top_10(client: TestClient) -> None:
    techs = "Python SQL Node.js JavaScript TypeScript React FastAPI Git Docker Scrum Linux Java"
    _offer(client, techs)
    assert len(client.get("/api/stats").json()["data"]["missing_requirements"]) == 10


def test_stats_on_empty_database(client: TestClient) -> None:
    data = client.get("/api/stats").json()["data"]
    assert data == {"missing_requirements": [], "applications_by_status": EMPTY_STATUSES}
