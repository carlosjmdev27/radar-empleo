import sqlite3
import threading
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.api.routes import reminder_sync as reminder_sync_routes
from app.clients.reminders import RemindersUnavailable
from app.config import Settings
from app.core.reminders import ReminderType
from app.main import create_app
from tests.conftest import FakeRemindersClient


def _offer(client: TestClient, title: str = "Backend", company: str = "Acme") -> str:
    r = client.post("/api/offers", json={"title": title, "company": company, "description": "x"})
    offer_id: str = r.json()["data"]["id"]
    return offer_id


def _change(client: TestClient, offer_id: str, status: str, **extra: str) -> dict[str, Any]:
    r = client.put(f"/api/offers/{offer_id}/application", json={"status": status, **extra})
    assert r.status_code == 200, r.text
    data: dict[str, Any] = r.json()["data"]
    return data


def _plus_days(changed_at: str, days: int) -> str:
    return (datetime.fromisoformat(changed_at) + timedelta(days=days)).isoformat()


def test_sent_creates_follow_up(client: TestClient, fake_reminders: FakeRemindersClient) -> None:
    offer_id = _offer(client)
    data = _change(client, offer_id, "sent")
    changed_at = data["history"][-1]["changed_at"]
    app_calls = fake_reminders.calls
    # Ya no se borra todo: solo el tipo que no toca, y se pone el que sí.
    assert app_calls[0] == ("delete_type", app_calls[0][1], "interview")
    assert app_calls[1][0] == "put"
    _, _, kind, title, due_at = app_calls[1]
    assert (kind, title) == ("follow_up", "Hacer seguimiento: Backend · Acme")
    assert due_at == _plus_days(changed_at, 7)
    assert data["reminder_sync"] == "synced"


def test_title_without_company_has_no_separator(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = client.post("/api/offers", json={"title": "Backend", "description": "x"}).json()[
        "data"
    ]["id"]
    _change(client, offer_id, "sent")
    assert fake_reminders.calls[1][3] == "Hacer seguimiento: Backend"


def test_interview_replaces_follow_up(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    _change(client, offer_id, "sent")
    interview = datetime.now(UTC) + timedelta(days=3)
    _change(client, offer_id, "interview", interview_at=interview.isoformat())
    last_two = fake_reminders.calls[-2:]
    assert last_two[0] == ("delete_type", last_two[0][1], "follow_up")
    assert last_two[1][:4] == (
        "put",
        last_two[1][1],
        "interview",
        "Entrevista mañana: Backend · Acme",
    )
    assert last_two[1][4] == (interview - timedelta(days=1)).isoformat()


def test_final_status_only_deletes(client: TestClient, fake_reminders: FakeRemindersClient) -> None:
    offer_id = _offer(client)
    _change(client, offer_id, "sent")
    fake_reminders.calls.clear()
    data = _change(client, offer_id, "rejected")
    assert [call[0] for call in fake_reminders.calls] == ["delete_type", "delete_type"]
    assert data["reminder_sync"] == "synced"


def test_reminders_down_keeps_status_pending(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    fake_reminders.fail = True
    data = _change(client, offer_id, "sent")
    assert data["status"] == "sent"
    assert data["reminder_sync"] == "pending"
    detail = client.get(f"/api/offers/{offer_id}").json()["data"]
    assert detail["application"]["reminder_sync"] == "pending"


def test_retry_endpoint_syncs_pending_without_duplicates(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    fake_reminders.fail = True
    _change(client, offer_id, "sent")
    fake_reminders.fail = False
    r = client.post("/api/reminder-sync")
    assert r.status_code == 200
    assert r.json() == {"success": True, "data": {"synced": 1, "failed": 0}}
    assert [c[0] for c in fake_reminders.calls] == ["delete_type", "put"]
    again = client.post("/api/reminder-sync").json()["data"]
    assert again == {"synced": 0, "failed": 0}
    detail = client.get(f"/api/offers/{offer_id}").json()["data"]
    assert detail["application"]["reminder_sync"] == "synced"


def test_retry_uses_original_change_time(
    client: TestClient, fake_reminders: FakeRemindersClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    offer_id = _offer(client)
    fake_reminders.fail = True
    changed_at = _change(client, offer_id, "sent")["history"][-1]["changed_at"]
    fake_reminders.fail = False
    # El reintento ocurre "tres horas después": si usara la hora actual, el test lo notaría
    # (sin esto, en Windows el reloj puede dar la misma hora en las dos llamadas).
    later = datetime.fromisoformat(changed_at) + timedelta(hours=3)
    monkeypatch.setattr(reminder_sync_routes, "utc_now", lambda: later)
    client.post("/api/reminder-sync")
    assert fake_reminders.calls[1][4] == _plus_days(changed_at, 7)


class PutFailsClient(FakeRemindersClient):
    """Borra bien pero falla al poner: el fallo parcial más delicado."""

    def put_reminder(self, *args: Any) -> None:
        self.attempts += 1
        raise RemindersUnavailable("simulado")


def test_partial_failure_delete_ok_put_fails_stays_pending_and_recovers(
    settings: Settings,
) -> None:
    broken = PutFailsClient()
    with TestClient(create_app(settings, reminders=broken)) as client:
        offer_id = _offer(client)
        assert _change(client, offer_id, "sent")["reminder_sync"] == "pending"
    assert broken.calls == [("delete_type", broken.calls[0][1], "interview")]
    healthy = FakeRemindersClient()
    with TestClient(create_app(settings, reminders=healthy)) as client:
        client.post("/api/reminder-sync")
        detail = client.get(f"/api/offers/{offer_id}").json()["data"]
    assert detail["application"]["reminder_sync"] == "synced"
    assert [c[0] for c in healthy.calls].count("put") == 1


def test_retry_stops_at_first_failure(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    fake_reminders.fail = True
    for title in ("A", "B", "C"):
        _change(client, _offer(client, title), "sent")
    fake_reminders.attempts = 0
    r = client.post("/api/reminder-sync")
    # "failed" cuenta todas las que siguen pendientes, aunque solo se intentó la primera.
    assert r.json()["data"] == {"synced": 0, "failed": 3}
    assert fake_reminders.attempts == 1


def test_delete_offer_with_reminders_down_is_503_and_keeps_offer(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    _change(client, offer_id, "sent")  # ya tiene recordatorios
    fake_reminders.fail = True
    r = client.delete(f"/api/offers/{offer_id}")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "REMINDERS_UNAVAILABLE"
    assert client.get(f"/api/offers/{offer_id}").status_code == 200


def test_delete_offer_deletes_its_reminders_first(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    _change(client, offer_id, "sent")
    fake_reminders.calls.clear()
    assert client.delete(f"/api/offers/{offer_id}").status_code == 204
    assert [c[0] for c in fake_reminders.calls] == ["delete"]


def test_delete_unknown_offer_is_404_without_calling_reminders(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    r = client.delete("/api/offers/33333333-3333-4333-8333-333333333333")
    assert r.status_code == 404
    assert fake_reminders.calls == []


def test_startup_retries_pending(settings: Settings, fake_reminders: FakeRemindersClient) -> None:
    fake_reminders.fail = True
    with TestClient(create_app(settings, reminders=fake_reminders)) as first:
        offer_id = _offer(first)
        _change(first, offer_id, "sent")
    fake_reminders.fail = False
    with TestClient(create_app(settings, reminders=fake_reminders)) as second:
        detail = second.get(f"/api/offers/{offer_id}").json()["data"]
    assert detail["application"]["reminder_sync"] == "synced"


def test_startup_survives_reminders_down(
    settings: Settings, fake_reminders: FakeRemindersClient
) -> None:
    fake_reminders.fail = True
    with TestClient(create_app(settings, reminders=fake_reminders)) as first:
        _change(first, _offer(first), "sent")
    with TestClient(create_app(settings, reminders=fake_reminders)) as second:
        assert second.get("/api/health").status_code == 200


class LockProbe(FakeRemindersClient):
    """Al recibir la llamada, intenta escribir en la BD desde otra conexión sin esperar."""

    def __init__(self, db_path: str) -> None:
        super().__init__()
        self.db_path = db_path
        self.could_write: list[bool] = []

    def delete_reminder(self, application_id: str, type: ReminderType) -> None:
        other = sqlite3.connect(self.db_path, timeout=0)
        try:
            other.execute("BEGIN IMMEDIATE")
            other.rollback()
            self.could_write.append(True)
        except sqlite3.OperationalError:
            self.could_write.append(False)
        finally:
            other.close()
        super().delete_reminder(application_id, type)


def test_status_change_does_not_wait_for_sync_inside_transaction(settings: Settings) -> None:
    probe = LockProbe(str(settings.db_path))
    with TestClient(create_app(settings, reminders=probe)) as client:
        _change(client, _offer(client), "sent")
    assert probe.could_write == [True]


def _utf16_len(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def test_long_title_is_cut_to_what_reminders_service_accepts(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    # Zod cuenta unidades UTF-16: un emoji ocupa 2. El total no debe pasar de 200.
    offer_id = _offer(client, title="😀" * 150, company="E" * 200)
    data = _change(client, offer_id, "sent")
    title = fake_reminders.calls[1][3]
    assert _utf16_len(title) <= 200
    assert title.startswith("Hacer seguimiento: 😀")
    assert data["reminder_sync"] == "synced"


class StatusChangerDuringPut(FakeRemindersClient):
    """Simula otro cambio de estado que se guarda mientras se habla con reminders-service."""

    def __init__(self, db_path: str) -> None:
        super().__init__()
        self.db_path = db_path

    def put_reminder(self, application_id: str, *args: Any) -> None:
        other = sqlite3.connect(self.db_path)
        with other:
            other.execute(
                "INSERT INTO status_history (id, application_id, status, changed_at)"
                " VALUES ('otro-cambio', ?, 'sent', '2999-01-01T00:00:00+00:00')",
                (application_id,),
            )
        other.close()
        super().put_reminder(application_id, *args)


def test_sync_is_not_marked_synced_if_status_changed_meanwhile(settings: Settings) -> None:
    probe = StatusChangerDuringPut(str(settings.db_path))
    with TestClient(create_app(settings, reminders=probe)) as client:
        offer_id = _offer(client)
        response = _change(client, offer_id, "sent")
        detail = client.get(f"/api/offers/{offer_id}").json()["data"]
    assert detail["application"]["reminder_sync"] == "pending"
    # La respuesta tampoco dice "synced": coincide con lo guardado.
    assert response["reminder_sync"] == "pending"


class LockHeldProbe(FakeRemindersClient):
    """Comprueba que cada llamada a reminders-service se hace con el cerrojo de sincronización."""

    lock: Any = None

    def __init__(self) -> None:
        super().__init__()
        self.held: list[bool] = []

    def _is_held(self) -> bool:
        # Desde otro hilo: si el cerrojo está tomado por la petición, no se puede adquirir.
        result: list[bool] = []

        def try_acquire() -> None:
            got = self.lock.acquire(blocking=False)
            if got:
                self.lock.release()
            result.append(not got)

        worker = threading.Thread(target=try_acquire)
        worker.start()
        worker.join()
        return result[0]

    def put_reminder(self, application_id: str, *args: Any) -> None:
        self.held.append(self._is_held())
        super().put_reminder(application_id, *args)

    def delete_reminders(self, application_id: str) -> None:
        self.held.append(self._is_held())
        super().delete_reminders(application_id)

    def delete_reminder(self, application_id: str, type: ReminderType) -> None:
        self.held.append(self._is_held())
        super().delete_reminder(application_id, type)


def test_sync_and_offer_delete_hold_the_sync_lock(settings: Settings) -> None:
    probe = LockHeldProbe()
    app = create_app(settings, reminders=probe)
    probe.lock = app.state.sync_lock
    with TestClient(app) as client:
        offer_id = _offer(client)
        _change(client, offer_id, "sent")
        client.post("/api/reminder-sync")
        assert client.delete(f"/api/offers/{offer_id}").status_code == 204
    assert probe.held == [True, True, True]


def test_rescheduled_interview_moves_its_reminder(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    _change(client, offer_id, "sent")
    first = datetime.now(UTC) + timedelta(days=3)
    _change(client, offer_id, "interview", interview_at=first.isoformat())
    later = datetime.now(UTC) + timedelta(days=6)
    _change(client, offer_id, "interview", interview_at=later.isoformat())
    assert fake_reminders.calls[-2][0] == "delete_type"
    assert fake_reminders.calls[-1][2] == "interview"
    assert fake_reminders.calls[-1][4] == (later - timedelta(days=1)).isoformat()


def test_abandoned_interview_only_deletes(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    _change(client, offer_id, "sent")
    when = datetime.now(UTC) + timedelta(days=3)
    _change(client, offer_id, "interview", interview_at=when.isoformat())
    fake_reminders.calls.clear()
    _change(client, offer_id, "rejected")
    assert [c[0] for c in fake_reminders.calls] == ["delete_type", "delete_type"]


def test_interview_in_two_hours_is_due_now_and_does_not_say_tomorrow(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    _change(client, offer_id, "sent")
    before = datetime.now(UTC)
    _change(client, offer_id, "interview", interview_at=(before + timedelta(hours=2)).isoformat())
    _, _, kind, title, due_at = fake_reminders.calls[-1]
    assert kind == "interview"
    assert before <= datetime.fromisoformat(due_at) <= datetime.now(UTC)
    assert "mañana" not in title
    assert title == "Entrevista en menos de 24 h: Backend · Acme"


def test_deleting_a_never_sent_offer_works_with_reminders_down(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    fake_reminders.fail = True
    assert client.delete(f"/api/offers/{offer_id}").status_code == 204
    assert fake_reminders.attempts == 0


class ExplodingReminders(FakeRemindersClient):
    def put_reminder(self, application_id: str, *args: Any) -> None:
        raise RuntimeError("fallo inesperado")


def test_unexpected_sync_error_keeps_the_change_and_answers_pending(settings: Settings) -> None:
    with TestClient(
        create_app(settings, reminders=ExplodingReminders()), raise_server_exceptions=False
    ) as client:
        offer_id = _offer(client)
        r = client.put(f"/api/offers/{offer_id}/application", json={"status": "sent"})
        assert r.status_code == 200
        assert r.json()["data"]["status"] == "sent"
        assert r.json()["data"]["reminder_sync"] == "pending"


def test_editing_title_or_company_updates_reminder_titles(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client, "Backend", "Acme")
    _change(client, offer_id, "sent")
    client.patch(f"/api/offers/{offer_id}", json={"title": "Frontend", "company": "Globex"})
    puts = [c for c in fake_reminders.calls if c[0] == "put"]
    assert "Frontend" in puts[-1][3] and "Globex" in puts[-1][3]
    # Misma fecha que antes y sin borrar el de seguimiento: reminders-service conserva "hecho".
    assert puts[-1][4] == puts[0][4]
    assert ("delete", puts[0][1]) not in fake_reminders.calls
    assert ("delete_type", puts[0][1], "follow_up") not in fake_reminders.calls
    detail = client.get(f"/api/offers/{offer_id}").json()["data"]
    assert detail["application"]["reminder_sync"] == "synced"


def test_renaming_keeps_the_due_date_of_an_interview_within_24_hours(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    # El caso que obligó a calcular desde el cambio y no desde "ahora": la fecha no se mueve
    # al renombrar, así reminders-service conserva "hecho".
    offer_id = _offer(client)
    _change(client, offer_id, "sent")
    soon = datetime.now(UTC) + timedelta(hours=2)
    _change(client, offer_id, "interview", interview_at=soon.isoformat())
    client.patch(f"/api/offers/{offer_id}", json={"title": "Otro"})
    interview_puts = [c for c in fake_reminders.calls if c[0] == "put" and c[2] == "interview"]
    assert len(interview_puts) == 2
    assert "Otro" in interview_puts[1][3]
    assert interview_puts[1][4] == interview_puts[0][4]


def test_editing_description_does_not_touch_reminders(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    _change(client, offer_id, "sent")
    calls = len(fake_reminders.calls)
    client.patch(f"/api/offers/{offer_id}", json={"description": "otra"})
    assert len(fake_reminders.calls) == calls


def test_editing_title_with_reminders_down_leaves_sync_pending(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    offer_id = _offer(client)
    _change(client, offer_id, "sent")
    fake_reminders.fail = True
    assert client.patch(f"/api/offers/{offer_id}", json={"title": "Otro"}).status_code == 200
    detail = client.get(f"/api/offers/{offer_id}").json()["data"]
    assert detail["application"]["reminder_sync"] == "pending"


def test_patch_only_syncs_its_own_application(
    client: TestClient, fake_reminders: FakeRemindersClient
) -> None:
    # Otra oferta queda pendiente con el servicio caído: editar esta no debe esperar por ella.
    other = _offer(client, "Otra")
    fake_reminders.fail = True
    _change(client, other, "sent")
    offer_id = _offer(client, "Backend")
    fake_reminders.attempts = 0
    client.patch(f"/api/offers/{offer_id}", json={"title": "Frontend"})
    assert fake_reminders.attempts == 0  # nunca cambió de estado: no tiene recordatorios
    fake_reminders.fail = False
    _change(client, offer_id, "sent")
    fake_reminders.fail = True
    fake_reminders.attempts = 0
    client.patch(f"/api/offers/{offer_id}", json={"description": "otra"})
    assert fake_reminders.attempts == 0  # sin cambio de título ni empresa
    client.patch(f"/api/offers/{offer_id}", json={"title": "Fullstack"})
    assert fake_reminders.attempts == 1  # solo su candidatura, y para en el primer fallo


class RenamerDuringPut(FakeRemindersClient):
    """Renombra la oferta mientras se sincroniza, como un PATCH que llega a la vez."""

    def __init__(self, db_path: str) -> None:
        super().__init__()
        self.db_path = db_path
        self.renamed = False

    def put_reminder(self, application_id: str, *args: Any) -> None:
        if not self.renamed:
            self.renamed = True
            other = sqlite3.connect(self.db_path)
            other.execute("UPDATE offers SET title = 'Renombrada'")
            other.commit()
            other.close()
        super().put_reminder(application_id, *args)


def test_sync_is_not_marked_synced_if_offer_was_renamed_meanwhile(settings: Settings) -> None:
    probe = RenamerDuringPut(str(settings.db_path))
    with TestClient(create_app(settings, reminders=probe)) as client:
        offer_id = _offer(client)
        response = _change(client, offer_id, "sent")
    assert response["reminder_sync"] == "pending"


def test_retry_continues_after_an_application_that_changed_meanwhile(
    settings: Settings, fake_reminders: FakeRemindersClient
) -> None:
    with TestClient(create_app(settings, reminders=fake_reminders)) as client:
        fake_reminders.fail = True
        first, second = _offer(client, "A"), _offer(client, "B")
        _change(client, first, "sent")
        _change(client, second, "sent")
    probe = RenamerDuringPut(str(settings.db_path))
    with TestClient(create_app(settings, reminders=probe)) as client:
        # Al arrancar se reintenta: la primera cambia a mitad, pero la segunda se intenta igual.
        detail = client.get(f"/api/offers/{second}").json()["data"]
    assert detail["application"]["reminder_sync"] == "synced"
