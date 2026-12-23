import pytest

from app.core.applications import STATUSES, Status, is_transition_allowed


@pytest.mark.parametrize(
    ("current", "new"),
    [
        ("saved", "sent"),
        ("sent", "interview"),
        ("interview", "offer_received"),
        ("interview", "interview"),
        ("saved", "rejected"),
        ("sent", "rejected"),
        ("interview", "rejected"),
    ],
)
def test_allowed_transitions(current: Status, new: Status) -> None:
    assert is_transition_allowed(current, new)


@pytest.mark.parametrize(
    ("current", "new"),
    [
        ("saved", "interview"),
        ("sent", "saved"),
        ("offer_received", "rejected"),
        ("rejected", "sent"),
        ("saved", "saved"),
        ("sent", "sent"),
    ],
)
def test_forbidden_transitions(current: Status, new: Status) -> None:
    assert not is_transition_allowed(current, new)


def test_statuses_in_order() -> None:
    assert STATUSES == ("saved", "sent", "interview", "offer_received", "rejected")
