from collections.abc import Iterator

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.config import Settings, load_settings
from app.main import create_app
from tests.conftest import TEST_INTERNAL_KEY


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


VALID_ENV = {"INTERNAL_API_KEY": TEST_INTERNAL_KEY}


def test_load_settings_uses_defaults() -> None:
    settings = load_settings(VALID_ENV)
    assert settings.db_path.as_posix() == "data/offers.sqlite"
    assert settings.reminders_url == "http://127.0.0.1:8001"
    assert settings.ai_enabled is False
    assert settings.ai_model == "claude-opus-5-6"


@pytest.mark.parametrize(
    "env",
    [
        {},
        {"INTERNAL_API_KEY": "corta"},
        {"INTERNAL_API_KEY": "cambia-esta-clave-por-una-larga-y-aleatoria"},
    ],
    ids=["missing", "short", "example"],
)
def test_load_settings_rejects_bad_internal_key(env: dict[str, str]) -> None:
    with pytest.raises(SystemExit) as caught:
        load_settings(env)
    assert "INTERNAL_API_KEY" in str(caught.value)
    assert "corta" not in str(caught.value)


@pytest.mark.parametrize("value", ["yes", "1", ""])
def test_load_settings_rejects_ai_enabled_that_is_not_true_or_false(value: str) -> None:
    with pytest.raises(SystemExit, match="AI_ENABLED"):
        load_settings({**VALID_ENV, "AI_ENABLED": value})


def test_load_settings_reads_ai_enabled_true() -> None:
    assert load_settings({**VALID_ENV, "AI_ENABLED": "true"}).ai_enabled is True


def test_settings_repr_hides_the_key() -> None:
    settings = load_settings(VALID_ENV)
    assert TEST_INTERNAL_KEY not in repr(settings)
    assert TEST_INTERNAL_KEY not in str(settings)


def test_load_settings_rejects_empty_path() -> None:
    with pytest.raises(SystemExit):
        load_settings({**VALID_ENV, "OFFERS_DB_PATH": "  "})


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


@pytest.mark.parametrize(
    "key",
    ["clave-con-eñe-0123456789-abcdefghijk", "clave-con\nsalto-0123456789-abcdefghijk"],
    ids=["non-ascii", "newline"],
)
def test_load_settings_rejects_non_printable_ascii_key(key: str) -> None:
    with pytest.raises(SystemExit) as caught:
        load_settings({"INTERNAL_API_KEY": key})
    assert "INTERNAL_API_KEY" in str(caught.value)
    assert key not in str(caught.value)


def test_load_settings_accepts_a_32_char_key_and_rejects_31() -> None:
    assert load_settings({"INTERNAL_API_KEY": "k" * 32}).internal_api_key == "k" * 32
    with pytest.raises(SystemExit):
        load_settings({"INTERNAL_API_KEY": "k" * 31})


@pytest.mark.parametrize("url", ["127.0.0.1:8001", "ftp://127.0.0.1:8001"])
def test_load_settings_rejects_reminders_url_without_http_scheme(url: str) -> None:
    with pytest.raises(SystemExit, match="REMINDERS_URL"):
        load_settings({**VALID_ENV, "REMINDERS_URL": url})


@pytest.mark.parametrize(
    "url",
    [
        "http://example.com:8001",
        "https://10.0.0.5:8001",
        "http://reminders.evil.net",
        "http://user@localhost:8001",
    ],
)
def test_load_settings_rejects_remote_reminders_url(url: str) -> None:
    # La clave interna viaja en cada llamada: solo puede ir a la propia máquina o a Docker.
    with pytest.raises(SystemExit, match="REMINDERS_URL"):
        load_settings({**VALID_ENV, "REMINDERS_URL": url})


@pytest.mark.parametrize(
    "url",
    [
        "http://127.0.0.1:8001",
        "http://localhost:8001",
        "http://[::1]:8001",
        "http://reminders-service:8001",
    ],
)
def test_load_settings_accepts_local_or_docker_reminders_url(url: str) -> None:
    assert load_settings({**VALID_ENV, "REMINDERS_URL": url}).reminders_url == url
