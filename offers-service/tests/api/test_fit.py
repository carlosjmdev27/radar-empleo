from fastapi.testclient import TestClient

DESIGN_OFFER = "Python, SQL, Node.js y Scrum.\nSe valora React."


def _offer_with_analysis(client: TestClient, description: str) -> str:
    oid: str = client.post(
        "/api/offers", json={"title": "Junior", "description": description}
    ).json()["data"]["id"]
    client.post(f"/api/offers/{oid}/analysis")
    return oid


def _add_skills(client: TestClient, skills: list[tuple[str, int]]) -> None:
    for name, level in skills:
        client.post("/api/skills", json={"name": name, "level": level})


def test_fit_matches_design_example(client: TestClient) -> None:
    _add_skills(client, [("Python", 3), ("SQL", 2), ("Node", 1), ("React", 2)])
    oid = _offer_with_analysis(client, DESIGN_OFFER)
    fit = client.get(f"/api/offers/{oid}").json()["data"]["fit"]
    assert fit["score"] == 67
    assert {i["name"]: i["status"] for i in fit["items"]} == {
        "python": "met",
        "sql": "met",
        "node.js": "partial",
        "scrum": "missing",
        "react": "met",
    }
    assert client.get("/api/offers").json()["data"][0]["fit_score"] == 67


def test_fit_recalculates_when_profile_changes(client: TestClient) -> None:
    _add_skills(client, [("Python", 3), ("SQL", 2), ("Node", 1), ("React", 2)])
    oid = _offer_with_analysis(client, DESIGN_OFFER)
    client.post("/api/skills", json={"name": "Scrum", "level": 2})
    assert client.get(f"/api/offers/{oid}").json()["data"]["fit"]["score"] == 89


def test_offer_without_requirements_has_null_score(client: TestClient) -> None:
    oid = _offer_with_analysis(client, "Sin tecnologías conocidas")
    assert client.get(f"/api/offers/{oid}").json()["data"]["fit"] == {"score": None, "items": []}
    assert client.get("/api/offers").json()["data"][0]["fit_score"] is None


def test_list_scores_each_offer_separately(client: TestClient) -> None:
    _add_skills(client, [("Python", 2)])
    _offer_with_analysis(client, "Python")
    _offer_with_analysis(client, "Docker")
    scores = [o["fit_score"] for o in client.get("/api/offers").json()["data"]]
    assert scores == [0, 100]
