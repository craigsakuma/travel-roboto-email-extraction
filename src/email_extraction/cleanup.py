"""Cleanup: grounding, then completeness (spec C2, C3)."""

from collections import Counter

from email_extraction.bookings import Booking, BookingType
from email_extraction.grounding import ground_booking
from email_extraction.result import Issue, IssueCode

MINIMUM_FIELDS: dict[BookingType, tuple[str, ...]] = {
    BookingType.FLIGHT: ("flight_number", "departure_location", "departure_time_original"),
    BookingType.TRANSPORTATION: ("departure_location", "departure_time_original"),
    BookingType.LODGING: ("property_name", "checkin_time_original"),
    BookingType.ACTIVITY: ("activity_name", "start_time_original"),
}


def check_completeness(booking: Booking, index: int) -> list[Issue]:
    """Return a `missing` issue for each minimum field that is empty or blank."""
    booking_type = BookingType(booking.booking_type)
    issues: list[Issue] = []
    for field in MINIMUM_FIELDS[booking_type]:
        value = getattr(booking, field)
        if value is None or not value.strip():
            issues.append(
                Issue(
                    booking_type=booking_type,
                    booking_index=index,
                    field=field,
                    code=IssueCode.MISSING,
                )
            )
    return issues


def clean_bookings(bookings: list[Booking], email: str) -> tuple[list[Booking], list[Issue]]:
    """Ground each booking, then check its completeness; incomplete bookings are kept."""
    seen: Counter[str] = Counter()
    cleaned: list[Booking] = []
    issues: list[Issue] = []
    for booking in bookings:
        index = seen[booking.booking_type]
        seen[booking.booking_type] += 1
        grounded, grounding_issues = ground_booking(booking, email, index)
        cleaned.append(grounded)
        issues.extend(grounding_issues)
        issues.extend(check_completeness(grounded, index))
    return cleaned, issues
