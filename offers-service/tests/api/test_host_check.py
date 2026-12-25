"""Cabecera Host: protección contra DNS rebinding (una web externa resuelta a 127.0.0.1)."""

import pytest
from fastapi.testclient import TestClient

from app.core.hosts import is_local_host


@pytest.mark.parametrize(
    "host",
    [
        "127.0.0.1:8000",
        "localhost",
        "localhost:5173",
        "[::1]:8000",
        "offers-service:8000",
        "testserver",
    ],
)
def test_local_hosts_are_accepted(client: TestClient, host: str) -> None:
    assert client.get("/api/health", headers={"host": host}).status_code == 200


@pytest.mark.parametrize("host", ["evil.example.com", "evil.example.com:8000", "10.0.0.5:8000", ""])
def test_other_hosts_are_rejected(client: TestClient, host: str) -> None:
    r = client.get("/api/health", headers={"host": host})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_HOST"
    # Las cabeceras seguras también van en el rechazo.
    assert r.headers["x-content-type-options"] == "nosniff"


def test_is_local_host_ignores_case_and_port() -> None:
    assert is_local_host("LOCALHOST:8000")
    assert not is_local_host("127.0.0.1.evil.com")


@pytest.mark.parametrize("host", ["134744072", "0x08080808", "134744072:8000"])
def test_numeric_ip_without_dots_is_not_local(host: str) -> None:
    # 134744072 es 8.8.8.8 escrito como un solo número: no es un nombre de Docker.
    assert not is_local_host(host)
