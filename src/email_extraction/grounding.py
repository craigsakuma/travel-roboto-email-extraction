"""Grounding: clear verbatim values that do not appear in the email (spec C3)."""

import re
from decimal import Decimal
from enum import StrEnum
from typing import Any

from email_extraction.bookings import Booking, BookingType
from email_extraction.result import Issue, IssueCode


class FieldKind(StrEnum):
    TEXT = "text"
    CODE = "code"
    PRICE = "price"
    NAMES = "names"
    UNCHECKED = "unchecked"


# Every booking field must be listed; an unlisted field raises instead of skipping grounding.
FIELD_KINDS: dict[str, FieldKind] = {
    "booking_type": FieldKind.UNCHECKED,
    "transport_type": FieldKind.UNCHECKED,
    "lodging_type": FieldKind.UNCHECKED,
    "activity_type": FieldKind.UNCHECKED,
    "price_currency": FieldKind.UNCHECKED,
    "flight_number": FieldKind.CODE,
    "confirmation_code": FieldKind.CODE,
    "price_amount": FieldKind.PRICE,
    "travelers": FieldKind.NAMES,
    "airline": FieldKind.TEXT,
    "provider_name": FieldKind.TEXT,
    "property_name": FieldKind.TEXT,
    "property_address": FieldKind.TEXT,
    "activity_name": FieldKind.TEXT,
    "location": FieldKind.TEXT,
    "departure_location": FieldKind.TEXT,
    "arrival_location": FieldKind.TEXT,
    "departure_time_original": FieldKind.TEXT,
    "arrival_time_original": FieldKind.TEXT,
    "checkin_time_original": FieldKind.TEXT,
    "checkout_time_original": FieldKind.TEXT,
    "start_time_original": FieldKind.TEXT,
    "end_time_original": FieldKind.TEXT,
}

_NUMBER = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")


def _normalize(text: str) -> str:
    return " ".join(text.casefold().split())


def _squash(text: str) -> str:
    return _normalize(text).replace(" ", "").replace("-", "")


def _text_grounded(value: str, email: str) -> bool:
    needle = _normalize(value)
    return bool(needle) and needle in _normalize(email)


def _code_grounded(value: str, email: str) -> bool:
    if _text_grounded(value, email):
        return True
    needle = _squash(value)
    return bool(needle) and needle in _squash(email)


def _price_grounded(amount: Decimal, email: str) -> bool:
    return any(Decimal(match.replace(",", "")) == amount for match in _NUMBER.findall(email))


def ground_booking(booking: Booking, email: str, index: int) -> tuple[Booking, list[Issue]]:
    """Return a copy of the booking with ungrounded values cleared, plus an issue for each."""
    booking_type = BookingType(booking.booking_type)
    updates: dict[str, Any] = {}
    issues: list[Issue] = []

    def flag(field: str) -> None:
        issues.append(
            Issue(
                booking_type=booking_type,
                booking_index=index,
                field=field,
                code=IssueCode.UNGROUNDED,
            )
        )

    for field in type(booking).model_fields:
        kind = FIELD_KINDS[field]
        value = getattr(booking, field)
        if kind is FieldKind.UNCHECKED or value is None:
            continue
        if kind is FieldKind.NAMES:
            kept = [name for name in value if _text_grounded(name, email)]
            for _ in range(len(value) - len(kept)):
                flag(field)
            if len(kept) != len(value):
                updates[field] = kept
            continue
        if kind is FieldKind.CODE:
            grounded = _code_grounded(value, email)
        elif kind is FieldKind.PRICE:
            grounded = _price_grounded(value, email)
        else:
            grounded = _text_grounded(value, email)
        if not grounded:
            updates[field] = None
            flag(field)

    return booking.model_copy(update=updates), issues
