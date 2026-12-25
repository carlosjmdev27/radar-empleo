"""Cliente HTTP de reminders-service (rutas /internal, protegidas con la clave compartida)."""

from datetime import UTC, datetime
from typing import Protocol

import httpx2

from app.core.reminders import ReminderType
from app.limits import REMINDERS_TIMEOUT_SECONDS


class RemindersUnavailable(Exception):
    """reminders-service no respondió bien: caído, lento o con un error."""


class RemindersClient(Protocol):
    def put_reminder(
        self, application_id: str, type: ReminderType, title: str, due_at: datetime
    ) -> None: ...

    def delete_reminders(self, application_id: str) -> None: ...

    def delete_reminder(self, application_id: str, type: ReminderType) -> None: ...


class HttpRemindersClient:
    def __init__(
        self, base_url: str, api_key: str, transport: httpx2.BaseTransport | None = None
    ) -> None:
        self._client = httpx2.Client(
            base_url=base_url,
            headers={"X-Internal-Key": api_key},
            timeout=REMINDERS_TIMEOUT_SECONDS,
            transport=transport,
            # Sin proxies del sistema: la clave nunca debe salir de la máquina.
            trust_env=False,
        )

    def put_reminder(
        self, application_id: str, type: ReminderType, title: str, due_at: datetime
    ) -> None:
        if due_at.tzinfo is None:
            raise ValueError("due_at debe llevar zona horaria")
        body = {"title": title, "due_at": due_at.astimezone(UTC).isoformat()}
        self._send("PUT", f"/internal/applications/{application_id}/reminders/{type}", body)

    def delete_reminders(self, application_id: str) -> None:
        self._send("DELETE", f"/internal/applications/{application_id}/reminders", None)

    def delete_reminder(self, application_id: str, type: ReminderType) -> None:
        self._send("DELETE", f"/internal/applications/{application_id}/reminders/{type}", None)

    def close(self) -> None:
        self._client.close()

    def _send(self, method: str, path: str, body: dict[str, str] | None) -> None:
        try:
            response = self._client.request(method, path, json=body)
        except httpx2.HTTPError as exc:
            # Solo el tipo de error: el mensaje no debe arrastrar cabeceras ni la clave.
            raise RemindersUnavailable(
                f"reminders-service no disponible ({type(exc).__name__})"
            ) from None
        if response.status_code != 200:
            raise RemindersUnavailable(f"reminders-service respondió {response.status_code}")
