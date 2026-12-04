import pytest
from pydantic import ValidationError

from email_extraction.bookings import (
    BookingType,
    FlightBooking,
    LodgingBooking,
    LodgingType,
)
from email_extraction.result import (
    ExtractionResult,
    Issue,
    IssueCode,
    Outcome,
    RejectionCategory,
    assemble_result,
)

FLIGHT = FlightBooking(airline="Delta")
LODGING = LodgingBooking(lodging_type=LodgingType.HOTEL, property_name="Ritz")


def failed(booking_type: BookingType) -> Issue:
    return Issue(
        booking_type=booking_type,
        booking_index=None,
        field=None,
        code=IssueCode.EXTRACTOR_FAILED,
    )


def test_r1_rejected_with_category_is_valid():
    result = ExtractionResult(
        outcome=Outcome.REJECTED,
        rejection_category=RejectionCategory.MARKETING,
        bookings=[],
        issues=[],
    )
    assert result.rejection_category == RejectionCategory.MARKETING


def test_r2_unknown_category_fails():
    with pytest.raises(ValidationError):
        ExtractionResult.model_validate(
            {"outcome": "rejected", "rejection_category": "spam", "bookings": [], "issues": []}
        )


def test_r3_rejected_without_category_fails():
    with pytest.raises(ValidationError):
        ExtractionResult(outcome=Outcome.REJECTED, rejection_category=None, bookings=[], issues=[])


def test_r4_extracted_with_category_fails():
    with pytest.raises(ValidationError):
        ExtractionResult(
            outcome=Outcome.EXTRACTED,
            rejection_category=RejectionCategory.MARKETING,
            bookings=[FLIGHT],
            issues=[],
        )


def test_r5_extracted_with_zero_bookings_fails():
    with pytest.raises(ValidationError):
        ExtractionResult(outcome=Outcome.EXTRACTED, rejection_category=None, bookings=[], issues=[])


def test_r6_error_without_bookings_or_category_is_valid():
    result = ExtractionResult(
        outcome=Outcome.ERROR, rejection_category=None, bookings=[], issues=[]
    )
    assert result.outcome == Outcome.ERROR


def test_r14_error_with_bookings_fails():
    with pytest.raises(ValidationError):
        ExtractionResult(
            outcome=Outcome.ERROR, rejection_category=None, bookings=[FLIGHT], issues=[]
        )


def test_r7_one_flight_is_extracted():
    result = assemble_result([FLIGHT], [], [BookingType.FLIGHT])
    assert result.outcome == Outcome.EXTRACTED
    assert result.rejection_category is None
    assert result.bookings == [FLIGHT]


def test_r8_nothing_found_is_rejected_insufficient_detail():
    result = assemble_result([], [], [BookingType.LODGING])
    assert result.outcome == Outcome.REJECTED
    assert result.rejection_category == RejectionCategory.INSUFFICIENT_DETAIL


def test_r9_every_requested_type_failed_is_error():
    issues = [failed(BookingType.FLIGHT), failed(BookingType.LODGING)]
    result = assemble_result([], issues, [BookingType.FLIGHT, BookingType.LODGING])
    assert result.outcome == Outcome.ERROR
    assert result.rejection_category is None
    assert result.issues == issues


def test_r10_one_type_failed_other_found_nothing_is_rejected():
    issues = [failed(BookingType.LODGING)]
    result = assemble_result([], issues, [BookingType.FLIGHT, BookingType.LODGING])
    assert result.outcome == Outcome.REJECTED
    assert result.rejection_category == RejectionCategory.INSUFFICIENT_DETAIL
    assert result.issues == issues


def test_r11_booking_plus_failure_is_extracted_and_keeps_issue():
    issues = [failed(BookingType.LODGING)]
    result = assemble_result([FLIGHT], issues, [BookingType.FLIGHT, BookingType.LODGING])
    assert result.outcome == Outcome.EXTRACTED
    assert result.bookings == [FLIGHT]
    assert result.issues == issues


def test_r12_nothing_requested_is_rejected():
    result = assemble_result([], [], [])
    assert result.outcome == Outcome.REJECTED
    assert result.rejection_category == RejectionCategory.INSUFFICIENT_DETAIL


def test_r13_bookings_ordered_by_type_then_email_order():
    second_flight = FlightBooking(airline="United")
    result = assemble_result(
        [LODGING, FLIGHT, second_flight], [], [BookingType.LODGING, BookingType.FLIGHT]
    )
    assert result.bookings == [FLIGHT, second_flight, LODGING]
