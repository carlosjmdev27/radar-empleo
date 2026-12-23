from collections.abc import Iterator

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.config import Settings, load_settings
from app.main import create_app


def test_health_returns_ok(client: TestClient) -> None:
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"success": True, "data": {"status": "ok"}}


def test_unknown_route_uses_error_envelope(client: TestClient) -> None:
    r = client.get("/api/nope")
    assert r.status_code == 404
    assert r.json()["success"] is False
    assert r.json()["error"]["code"] == "NOT_FOUND"


def test_wrong_method_uses_error_envelope(client: TestClient) -> None:
    r = client.delete("/api/health")
    assert r.status_code == 405
    assert r.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_security_headers_present(client: TestClient) -> None:
    h = client.get("/api/health").headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"
    assert h["referrer-policy"] == "no-referrer"
    assert "default-src 'none'" in h["content-security-policy"]


def test_docs_page_not_blocked_by_csp(client: TestClient) -> None:
    r = client.get("/docs")
    assert r.status_code == 200
    assert "content-security-policy" not in r.headers


def test_body_over_limit_returns_413(client: TestClient) -> None:
    r = client.post("/api/health", content=b"x" * (64 * 1024 + 1))
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_chunked_body_over_limit_returns_413(settings: Settings) -> None:
    app = create_app(settings)

    @app.post("/api/echo")
    async def echo(request: Request) -> dict[str, int]:
        return {"size": len(await request.body())}

    def chunks() -> Iterator[bytes]:
        for _ in range(65):
            yield b"x" * 1024

    with TestClient(app, raise_server_exceptions=False) as test_client:
        r = test_client.post("/api/echo", content=chunks())
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_unhandled_error_hides_trace(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/api/boom")
    def boom() -> None:
        raise RuntimeError("secret detail")

    with TestClient(app, raise_server_exceptions=False) as test_client:
        r = test_client.get("/api/boom")
    assert r.status_code == 500
    assert r.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "secret" not in r.text


def test_load_settings_uses_default_path() -> None:
    assert load_settings({}).db_path.as_posix() == "data/offers.sqlite"


def test_load_settings_rejects_empty_path() -> None:
    with pytest.raises(SystemExit):
        load_settings({"OFFERS_DB_PATH": "  "})


def test_chunked_body_over_limit_returns_413_on_model_route(settings: Settings) -> None:
    app = create_app(settings)

    class Payload(BaseModel):
        text: str

    @app.post("/api/model")
    def model_route(body: Payload) -> dict[str, int]:
        return {"size": len(body.text)}

    def chunks() -> Iterator[bytes]:
        yield b'{"text": "'
        for _ in range(70):
            yield b"x" * 1024
        yield b'"}'

    with TestClient(app, raise_server_exceptions=False) as test_client:
        r = test_client.post("/api/model", content=chunks())
    assert r.status_code == 413
    assert r.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_413_has_security_headers(client: TestClient) -> None:
    r = client.post("/api/health", content=b"x" * (64 * 1024 + 1))
    assert r.headers["x-content-type-options"] == "nosniff"


def test_500_has_security_headers(settings: Settings) -> None:
    app = create_app(settings)

    @app.get("/api/boom")
    def boom() -> None:
        raise RuntimeError("secret detail")

    with TestClient(app, raise_server_exceptions=False) as test_client:
        r = test_client.get("/api/boom")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
