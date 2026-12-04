"""The extraction result and its outcome rules (spec C5)."""

from enum import StrEnum
from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

from email_extraction.bookings import Booking, BookingType


class Outcome(StrEnum):
    EXTRACTED = "extracted"
    REJECTED = "rejected"
    ERROR = "error"


class RejectionCategory(StrEnum):
    NON_TRAVEL = "non_travel"
    MARKETING = "marketing"
    INSUFFICIENT_DETAIL = "insufficient_detail"
    UNREADABLE = "unreadable"


class IssueCode(StrEnum):
    MISSING = "missing"
    UNGROUNDED = "ungrounded"
    UNRESOLVED_AIRPORT = "unresolved_airport"
    EXTRACTOR_FAILED = "extractor_failed"


class Issue(BaseModel):
    """A problem found with one booking, one field, or a whole extractor run."""

    model_config = ConfigDict(extra="forbid")

    booking_type: BookingType
    booking_index: int | None
    field: str | None
    code: IssueCode


class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: Outcome
    rejection_category: RejectionCategory | None
    bookings: list[Booking]
    issues: list[Issue]

    @model_validator(mode="after")
    def _check_outcome_rules(self) -> Self:
        if self.outcome == Outcome.REJECTED and self.rejection_category is None:
            raise ValueError("a rejected result needs a rejection_category")
        if self.outcome != Outcome.REJECTED and self.rejection_category is not None:
            raise ValueError("only a rejected result may have a rejection_category")
        if self.outcome == Outcome.EXTRACTED and not self.bookings:
            raise ValueError("an extracted result needs at least one booking")
        if self.outcome == Outcome.ERROR and self.bookings:
            raise ValueError("an error result carries no bookings")
        return self


_TYPE_ORDER = {booking_type: position for position, booking_type in enumerate(BookingType)}


def assemble_result(
    bookings: list[Booking], issues: list[Issue], requested: list[BookingType]
) -> ExtractionResult:
    """Pick the outcome from what the extractors returned; issues pass through unchanged."""
    ordered = sorted(bookings, key=lambda booking: _TYPE_ORDER[BookingType(booking.booking_type)])
    if ordered:
        return ExtractionResult(
            outcome=Outcome.EXTRACTED, rejection_category=None, bookings=ordered, issues=issues
        )
    failed_types = {
        issue.booking_type for issue in issues if issue.code == IssueCode.EXTRACTOR_FAILED
    }
    if requested and set(requested) <= failed_types:
        return ExtractionResult(
            outcome=Outcome.ERROR, rejection_category=None, bookings=[], issues=issues
        )
    return ExtractionResult(
        outcome=Outcome.REJECTED,
        rejection_category=RejectionCategory.INSUFFICIENT_DETAIL,
        bookings=[],
        issues=issues,
    )
