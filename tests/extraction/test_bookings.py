import pytest
from pydantic import TypeAdapter, ValidationError

from email_extraction.bookings import (
    ActivityBooking,
    Booking,
    FlightBooking,
    LodgingBooking,
    TransportationBooking,
)

COMMON = ["confirmation_code", "price_amount", "price_currency", "travelers"]

C1_FIELDS = {
    FlightBooking: [
        "airline",
        "flight_number",
        "departure_location",
        "departure_time_original",
        "arrival_location",
        "arrival_time_original",
        *COMMON,
    ],
    TransportationBooking: [
        "transport_type",
        "provider_name",
        "departure_location",
        "departure_time_original",
        "arrival_location",
        "arrival_time_original",
        *COMMON,
    ],
    LodgingBooking: [
        "lodging_type",
        "provider_name",
        "property_name",
        "property_address",
        "checkin_time_original",
        "checkout_time_original",
        *COMMON,
    ],
    ActivityBooking: [
        "activity_type",
        "activity_name",
        "location",
        "start_time_original",
        "end_time_original",
        *COMMON,
    ],
}


def test_b1_flight_defaults_to_all_none():
    flight = FlightBooking()
    for name in C1_FIELDS[FlightBooking]:
        if name == "travelers":
            assert flight.travelers == []
        else:
            assert getattr(flight, name) is None


def test_b2_transport_type_is_required():
    with pytest.raises(ValidationError):
        TransportationBooking()


def test_b3_enum_is_not_coerced():
    with pytest.raises(ValidationError):
        LodgingBooking(lodging_type="castle")


def test_b4_other_is_a_valid_activity_type():
    assert ActivityBooking(activity_type="other").activity_type == "other"


def test_b5_negative_price_rejected():
    with pytest.raises(ValidationError):
        FlightBooking(price_amount=-1)


@pytest.mark.parametrize("code", ["usd", "US"])
def test_b6_bad_currency_rejected(code):
    with pytest.raises(ValidationError):
        FlightBooking(price_currency=code)


def test_b7_unknown_key_rejected():
    with pytest.raises(ValidationError):
        FlightBooking(seat="12A")


def test_b8_lodging_round_trips_through_booking_union():
    original = LodgingBooking(
        lodging_type="hotel",
        property_name="Harbor Inn",
        price_amount="120.50",
        price_currency="USD",
        travelers=["Ana Ruiz"],
    )
    parsed = TypeAdapter(Booking).validate_json(original.model_dump_json())
    assert isinstance(parsed, LodgingBooking)
    assert parsed == original


@pytest.mark.parametrize("model", list(C1_FIELDS))
def test_b9_field_names_match_c1(model):
    assert set(model.model_fields) == {*C1_FIELDS[model], "booking_type"}
