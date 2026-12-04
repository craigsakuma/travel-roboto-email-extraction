"""Booking schemas: the fields the LLM fills for each booking type (spec C1)."""

from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class BookingType(StrEnum):
    FLIGHT = "flight"
    TRANSPORTATION = "transportation"
    LODGING = "lodging"
    ACTIVITY = "activity"


class TransportType(StrEnum):
    TRAIN = "train"
    BUS = "bus"
    FERRY = "ferry"
    RENTAL_CAR = "rental_car"
    RIDESHARE = "rideshare"
    OTHER = "other"


class LodgingType(StrEnum):
    HOTEL = "hotel"
    VACATION_RENTAL = "vacation_rental"
    FAMILY = "family"
    HOSTEL = "hostel"
    OTHER = "other"


class ActivityType(StrEnum):
    RESTAURANT = "restaurant"
    TOUR = "tour"
    MUSEUM = "museum"
    EVENT = "event"
    ATTRACTION = "attraction"
    OTHER = "other"


_TIME_NOTE = "Date and time text exactly as the email writes it."


class _BookingBase(BaseModel):
    """Fields every booking type shares."""

    model_config = ConfigDict(extra="forbid")

    confirmation_code: str | None = None
    price_amount: Decimal | None = Field(default=None, ge=0, description="Amount charged.")
    price_currency: str | None = Field(
        default=None, pattern=r"^[A-Z]{3}$", description="3-letter ISO currency code."
    )
    travelers: list[str] = Field(default_factory=list, description="Full names.")


class FlightBooking(_BookingBase):
    """One flight segment."""

    booking_type: Literal["flight"] = "flight"
    airline: str | None = None
    flight_number: str | None = None
    departure_location: str | None = None
    departure_time_original: str | None = Field(default=None, description=_TIME_NOTE)
    arrival_location: str | None = None
    arrival_time_original: str | None = Field(default=None, description=_TIME_NOTE)


class TransportationBooking(_BookingBase):
    """Train, bus, ferry, rental car, rideshare or other ground or water transport."""

    booking_type: Literal["transportation"] = "transportation"
    transport_type: TransportType
    provider_name: str | None = None
    departure_location: str | None = None
    departure_time_original: str | None = Field(default=None, description=_TIME_NOTE)
    arrival_location: str | None = None
    arrival_time_original: str | None = Field(default=None, description=_TIME_NOTE)


class LodgingBooking(_BookingBase):
    """A stay at a hotel, rental, relative's home or hostel."""

    booking_type: Literal["lodging"] = "lodging"
    lodging_type: LodgingType
    provider_name: str | None = None
    property_name: str | None = None
    property_address: str | None = None
    checkin_time_original: str | None = Field(default=None, description=_TIME_NOTE)
    checkout_time_original: str | None = Field(default=None, description=_TIME_NOTE)


class ActivityBooking(_BookingBase):
    """A restaurant, tour, museum, event or attraction."""

    booking_type: Literal["activity"] = "activity"
    activity_type: ActivityType
    activity_name: str | None = None
    location: str | None = None
    start_time_original: str | None = Field(default=None, description=_TIME_NOTE)
    end_time_original: str | None = Field(default=None, description=_TIME_NOTE)


Booking = Annotated[
    FlightBooking | TransportationBooking | LodgingBooking | ActivityBooking,
    Field(discriminator="booking_type"),
]
