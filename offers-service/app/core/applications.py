"""Estados de una candidatura y cambios permitidos (máquina de estados)."""

from typing import Literal

Status = Literal["saved", "sent", "interview", "offer_received", "rejected"]
STATUSES: tuple[Status, ...] = ("saved", "sent", "interview", "offer_received", "rejected")

# interview → interview permite cambiar la fecha. offer_received y rejected son finales.
_ALLOWED: dict[Status, frozenset[Status]] = {
    "saved": frozenset({"sent", "rejected"}),
    "sent": frozenset({"interview", "rejected"}),
    "interview": frozenset({"interview", "offer_received", "rejected"}),
    "offer_received": frozenset(),
    "rejected": frozenset(),
}


def is_transition_allowed(current: Status, new: Status) -> bool:
    return new in _ALLOWED[current]
