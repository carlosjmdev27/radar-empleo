from datetime import UTC, datetime, timedelta

import pytest

from app.core.applications import Status
from app.core.reminders import DesiredReminder, desired_reminders

NOW = datetime(2027, 1, 10, 12, 0, tzinfo=UTC)
CHANGED = datetime(2027, 1, 9, 8, 30, tzinfo=UTC)


def test_sent_creates_follow_up_seven_days_after_the_change() -> None:
    assert desired_reminders("sent", None, CHANGED, NOW) == [
        DesiredReminder(type="follow_up", due_at=CHANGED + timedelta(days=7))
    ]


def test_interview_in_three_days_is_due_one_day_before() -> None:
    interview = NOW + timedelta(days=3)
    assert desired_reminders("interview", interview, CHANGED, NOW) == [
        DesiredReminder(type="interview", due_at=interview - timedelta(days=1))
    ]


def test_interview_in_two_hours_is_due_now() -> None:
    interview = NOW + timedelta(hours=2)
    assert desired_reminders("interview", interview, CHANGED, NOW) == [
        DesiredReminder(type="interview", due_at=NOW)
    ]


def test_interview_without_date_creates_nothing() -> None:
    assert desired_reminders("interview", None, CHANGED, NOW) == []


@pytest.mark.parametrize("status", ["saved", "offer_received", "rejected"])
def test_other_statuses_create_nothing(status: Status) -> None:
    assert desired_reminders(status, NOW + timedelta(days=3), CHANGED, NOW) == []
