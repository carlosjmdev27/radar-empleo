import json
from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone

import httpx2
import pytest

from app.clients.reminders import HttpRemindersClient, RemindersUnavailable
from tests.conftest import TEST_INTERNAL_KEY

APP_ID = "11111111-1111-4111-8111-111111111111"
BASE = "http://127.0.0.1:8001"


def client_with(handler: httpx2.MockTransport) -> HttpRemindersClient:
    return HttpRemindersClient(BASE, TEST_INTERNAL_KEY, transport=handler)


def test_put_reminder_sends_route_header_and_utc_body() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json={"success": True, "data": {}})

    madrid = timezone(timedelta(hours=1))
    client_with(httpx2.MockTransport(handler)).put_reminder(
        APP_ID,
        "interview",
        "Entrevista mañana: Backend · Acme",
        datetime(2027, 1, 10, 9, 0, tzinfo=madrid),
    )
    request = seen[0]
    assert request.method == "PUT"
    assert str(request.url) == f"{BASE}/internal/applications/{APP_ID}/reminders/interview"
    assert request.headers["X-Internal-Key"] == TEST_INTERNAL_KEY
    assert json.loads(request.content) == {
        "title": "Entrevista mañana: Backend · Acme",
        "due_at": "2027-01-10T08:00:00+00:00",
    }


def test_delete_reminders_sends_route_and_header() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json={"success": True, "data": {"deleted": 0}})

    client_with(httpx2.MockTransport(handler)).delete_reminders(APP_ID)
    assert seen[0].method == "DELETE"
    assert str(seen[0].url) == f"{BASE}/internal/applications/{APP_ID}/reminders"
    assert seen[0].headers["X-Internal-Key"] == TEST_INTERNAL_KEY


def test_delete_reminder_sends_route_with_type() -> None:
    seen: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(200, json={"success": True, "data": {"deleted": 1}})

    client_with(httpx2.MockTransport(handler)).delete_reminder(APP_ID, "interview")
    assert seen[0].method == "DELETE"
    assert str(seen[0].url) == f"{BASE}/internal/applications/{APP_ID}/reminders/interview"
    assert seen[0].headers["X-Internal-Key"] == TEST_INTERNAL_KEY


def _status(code: int) -> httpx2.MockTransport:
    return httpx2.MockTransport(lambda _request: httpx2.Response(code, json={"success": False}))


def _raise(error: Exception) -> httpx2.MockTransport:
    def handler(_request: httpx2.Request) -> httpx2.Response:
        raise error

    return httpx2.MockTransport(handler)


@pytest.mark.parametrize(
    "transport",
    [
        _status(500),
        _status(401),
        _raise(httpx2.ReadTimeout("lento")),
        _raise(httpx2.ConnectError("rechazada")),
    ],
    ids=["500", "401", "timeout", "connection-refused"],
)
def test_failures_raise_reminders_unavailable_without_the_key(
    transport: httpx2.MockTransport,
) -> None:
    client = client_with(transport)
    calls: list[Callable[[], None]] = [
        lambda: client.put_reminder(APP_ID, "follow_up", "t", datetime(2027, 1, 1, tzinfo=UTC)),
        lambda: client.delete_reminders(APP_ID),
    ]
    for call in calls:
        with pytest.raises(RemindersUnavailable) as caught:
            call()
        assert TEST_INTERNAL_KEY not in str(caught.value)


def test_ignores_proxy_environment_variables(monkeypatch: pytest.MonkeyPatch) -> None:
    # La clave no debe salir de la máquina hacia un proxy configurado en el sistema.
    monkeypatch.setenv("HTTP_PROXY", "http://proxy.invalid:3128")
    monkeypatch.delenv("NO_PROXY", raising=False)
    client = HttpRemindersClient(BASE, TEST_INTERNAL_KEY)
    assert client._client.trust_env is False
    client.close()


def test_rejects_naive_due_at() -> None:
    client = client_with(httpx2.MockTransport(lambda _r: httpx2.Response(200)))
    with pytest.raises(ValueError, match="zona horaria"):
        client.put_reminder(APP_ID, "follow_up", "t", datetime(2027, 1, 1))  # noqa: DTZ001
