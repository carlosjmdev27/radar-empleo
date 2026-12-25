from datetime import UTC, datetime, timedelta

import pytest

from app.core.applications import Status
from app.core.reminders import DesiredReminder, desired_reminders

CHANGED = datetime(2027, 1, 9, 8, 30, tzinfo=UTC)


def test_sent_creates_follow_up_seven_days_after_the_change() -> None:
    assert desired_reminders("sent", None, CHANGED) == [
        DesiredReminder(type="follow_up", due_at=CHANGED + timedelta(days=7))
    ]


def test_interview_in_three_days_is_due_one_day_before() -> None:
    interview = CHANGED + timedelta(days=3)
    assert desired_reminders("interview", interview, CHANGED) == [
        DesiredReminder(type="interview", due_at=interview - timedelta(days=1))
    ]


def test_interview_two_hours_after_the_change_is_due_at_the_change() -> None:
    # Se calcula desde el cambio y no desde "ahora": así la fecha no cambia al volver a
    # sincronizar (al renombrar la oferta o reintentar) y el recordatorio hecho sigue hecho.
    interview = CHANGED + timedelta(hours=2)
    assert desired_reminders("interview", interview, CHANGED) == [
        DesiredReminder(type="interview", due_at=CHANGED)
    ]


def test_interview_without_date_creates_nothing() -> None:
    assert desired_reminders("interview", None, CHANGED) == []


@pytest.mark.parametrize("status", ["saved", "offer_received", "rejected"])
def test_other_statuses_create_nothing(status: Status) -> None:
    assert desired_reminders(status, CHANGED + timedelta(days=3), CHANGED) == []
