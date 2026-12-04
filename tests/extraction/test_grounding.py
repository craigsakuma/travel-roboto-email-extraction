from decimal import Decimal

import pytest

from email_extraction.bookings import (
    ActivityBooking,
    FlightBooking,
    LodgingBooking,
    LodgingType,
    TransportationBooking,
    TransportType,
)
from email_extraction.grounding import FIELD_KINDS, ground_booking
from email_extraction.result import IssueCode

ALL_MODELS = [FlightBooking, TransportationBooking, LodgingBooking, ActivityBooking]


def test_u1_code_ignores_space_in_value():
    booking = FlightBooking(flight_number="UA 200")
    grounded, issues = ground_booking(booking, "Your flight UA200 departs", 0)
    assert grounded.flight_number == "UA 200"
    assert issues == []


def test_u2_text_collapses_whitespace_and_case():
    booking = LodgingBooking(lodging_type=LodgingType.HOTEL, property_name="Harbor Inn")
    grounded, issues = ground_booking(booking, "Stay at HARBOR\n  INN downtown", 0)
    assert grounded.property_name == "Harbor Inn"
    assert issues == []


def test_u3_ungrounded_text_is_cleared_with_issue():
    booking = FlightBooking(departure_location="SFO")
    grounded, issues = ground_booking(booking, "Leaving from San Francisco", 2)
    assert grounded.departure_location is None
    assert len(issues) == 1
    assert issues[0].code == IssueCode.UNGROUNDED
    assert issues[0].field == "departure_location"
    assert issues[0].booking_index == 2
    assert issues[0].booking_type == "flight"


def test_u4_price_matches_formatted_amount():
    booking = FlightBooking(price_amount=Decimal("1234.5"))
    grounded, issues = ground_booking(booking, "Total: $1,234.50", 0)
    assert grounded.price_amount == Decimal("1234.5")
    assert issues == []


def test_price_matches_dollar_thousands_amount():
    booking = FlightBooking(price_amount=Decimal("1234"))
    grounded, issues = ground_booking(booking, "Total: $1,234", 0)
    assert grounded.price_amount == Decimal("1234")
    assert issues == []


def test_price_does_not_join_comma_separated_list():
    booking = FlightBooking(price_amount=Decimal("123"))
    grounded, issues = ground_booking(booking, "rooms 1,2,3", 0)
    assert grounded.price_amount is None
    assert [(i.field, i.code) for i in issues] == [("price_amount", IssueCode.UNGROUNDED)]


def test_u5_price_does_not_match_inside_phone_number():
    booking = FlightBooking(price_amount=Decimal("999"))
    grounded, issues = ground_booking(booking, "Call 555-9990 for help", 0)
    assert grounded.price_amount is None
    assert [(i.field, i.code) for i in issues] == [("price_amount", IssueCode.UNGROUNDED)]


def test_u6_ungrounded_traveler_removed_others_kept():
    booking = FlightBooking(travelers=["Ana Ruiz", "Bo Chen"])
    grounded, issues = ground_booking(booking, "Passenger: ana ruiz", 0)
    assert grounded.travelers == ["Ana Ruiz"]
    assert [(i.field, i.code) for i in issues] == [("travelers", IssueCode.UNGROUNDED)]


def test_u6_one_issue_per_removed_traveler_order_kept():
    booking = FlightBooking(travelers=["Zed One", "Ana Ruiz", "Bo Chen"])
    grounded, issues = ground_booking(booking, "Ana Ruiz", 0)
    assert grounded.travelers == ["Ana Ruiz"]
    assert len(issues) == 2


def test_u8_enum_type_not_checked():
    booking = TransportationBooking(transport_type=TransportType.TRAIN)
    grounded, issues = ground_booking(booking, "Your ride is booked", 0)
    assert grounded.transport_type == TransportType.TRAIN
    assert issues == []


def test_k1_currency_not_checked():
    booking = FlightBooking(price_currency="USD")
    grounded, issues = ground_booking(booking, "Total $50", 0)
    assert grounded.price_currency == "USD"
    assert issues == []


def test_k2_code_ignores_hyphen_in_value():
    booking = FlightBooking(confirmation_code="abc-123")
    grounded, issues = ground_booking(booking, "Confirmation ABC123", 0)
    assert grounded.confirmation_code == "abc-123"
    assert issues == []


@pytest.mark.parametrize("model", ALL_MODELS)
def test_k3_every_field_is_classified(model):
    missing = set(model.model_fields) - set(FIELD_KINDS)
    assert not missing


def test_unknown_field_raises(monkeypatch):
    booking = FlightBooking(airline="Delta")
    monkeypatch.delitem(FIELD_KINDS, "airline")
    with pytest.raises(KeyError):
        ground_booking(booking, "Delta", 0)


def test_empty_string_is_ungrounded():
    booking = FlightBooking(airline="")
    grounded, issues = ground_booking(booking, "Delta flight", 0)
    assert grounded.airline is None
    assert [(i.field, i.code) for i in issues] == [("airline", IssueCode.UNGROUNDED)]


def test_blank_traveler_removed():
    booking = FlightBooking(travelers=["Ana Ruiz", "  "])
    grounded, issues = ground_booking(booking, "Passenger: Ana Ruiz", 0)
    assert grounded.travelers == ["Ana Ruiz"]
    assert [(i.field, i.code) for i in issues] == [("travelers", IssueCode.UNGROUNDED)]


def test_k4_none_and_empty_travelers_not_checked():
    booking = ActivityBooking(activity_type="tour")
    grounded, issues = ground_booking(booking, "", 0)
    assert grounded == booking
    assert issues == []


def test_k5_issue_never_carries_value():
    booking = FlightBooking(airline="SecretAir", travelers=["Qux Zed"])
    _, issues = ground_booking(booking, "nothing here", 1)
    assert len(issues) == 2
    for issue in issues:
        assert "SecretAir" not in issue.model_dump_json()
        assert "Qux" not in issue.model_dump_json()


def test_input_booking_not_mutated():
    booking = FlightBooking(airline="Delta", travelers=["Ana Ruiz"])
    ground_booking(booking, "nothing", 0)
    assert booking.airline == "Delta"
    assert booking.travelers == ["Ana Ruiz"]
