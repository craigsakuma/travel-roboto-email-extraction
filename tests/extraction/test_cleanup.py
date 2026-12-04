from email_extraction.bookings import (
    ActivityBooking,
    FlightBooking,
    LodgingBooking,
    LodgingType,
    TransportationBooking,
    TransportType,
)
from email_extraction.cleanup import check_completeness, clean_bookings
from email_extraction.result import IssueCode

FLIGHT_EMAIL = "Flight UA200 from Denver departs 9 Jan 2027 at 8:00 am"


def test_u7_transportation_missing_departure_time():
    booking = TransportationBooking(transport_type=TransportType.TRAIN, departure_location="Denver")
    issues = check_completeness(booking, 0)
    assert len(issues) == 1
    assert issues[0].code == IssueCode.MISSING
    assert issues[0].field == "departure_time_original"
    assert issues[0].booking_type == "transportation"


def test_m1_complete_flight_has_no_issues():
    booking = FlightBooking(
        flight_number="UA200",
        departure_location="Denver",
        departure_time_original="9 Jan 2027 at 8:00 am",
    )
    cleaned, issues = clean_bookings([booking], FLIGHT_EMAIL)
    assert issues == []
    assert cleaned == [booking]


def test_m2_empty_lodging_misses_both_minimums():
    booking = LodgingBooking(lodging_type=LodgingType.HOTEL)
    issues = check_completeness(booking, 0)
    assert [(i.code, i.field) for i in issues] == [
        (IssueCode.MISSING, "property_name"),
        (IssueCode.MISSING, "checkin_time_original"),
    ]


def test_m3_ungrounded_minimum_field_gets_both_issues_and_booking_kept():
    booking = FlightBooking(
        flight_number="DL999",
        departure_location="Denver",
        departure_time_original="9 Jan 2027 at 8:00 am",
    )
    cleaned, issues = clean_bookings([booking], FLIGHT_EMAIL)
    assert [(i.code, i.field) for i in issues] == [
        (IssueCode.UNGROUNDED, "flight_number"),
        (IssueCode.MISSING, "flight_number"),
    ]
    assert len(cleaned) == 1
    assert cleaned[0].flight_number is None


def test_m4_booking_index_counts_within_type():
    complete = LodgingBooking(
        lodging_type=LodgingType.HOTEL,
        property_name="Harbor Inn",
        checkin_time_original="9 Jan",
    )
    incomplete = LodgingBooking(lodging_type=LodgingType.HOTEL)
    flight = FlightBooking(
        flight_number="UA200",
        departure_location="Denver",
        departure_time_original="9 Jan 2027 at 8:00 am",
    )
    email = f"{FLIGHT_EMAIL}. Harbor Inn check-in 9 Jan"
    cleaned, issues = clean_bookings([complete, flight, incomplete], email)
    assert len(cleaned) == 3
    assert [type(b) for b in cleaned] == [LodgingBooking, FlightBooking, LodgingBooking]
    assert {i.booking_index for i in issues} == {1}
    assert all(i.booking_type == "lodging" for i in issues)


def test_m5_cleanup_never_fills_in_fields():
    booking = ActivityBooking(activity_type="tour", activity_name="Canyon Walk")
    cleaned, _ = clean_bookings([booking], "Canyon Walk tour")
    before = booking.model_dump()
    after = cleaned[0].model_dump()
    for field, value in before.items():
        if value in (None, [], ""):
            assert after[field] in (None, [], "")


def test_blank_string_counts_as_missing():
    booking = LodgingBooking(
        lodging_type=LodgingType.HOTEL, property_name="  ", checkin_time_original="9 Jan"
    )
    issues = check_completeness(booking, 0)
    assert [i.field for i in issues] == ["property_name"]
