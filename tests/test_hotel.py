from datetime import date, datetime
from decimal import Decimal

import pytest

from rocamonti.exceptions import (
    ConflictError,
    DataValidationError,
    InvalidTransitionError,
    NotFoundError,
    OverlapError,
    RoomNotFoundError,
)
from rocamonti.hotel import Hotel
from rocamonti.models import (
    DocumentType,
    Guest,
    Reservation,
    ReservationStatus,
    Room,
    RoomType,
)


@pytest.fixture
def hotel():
    """Creates a hotel new and clean hotel instance."""
    return Hotel()


@pytest.fixture
def sample_room():
    return Room(
        room_number=101, room_type=RoomType.SINGLE, nightly_rate=Decimal("100.00")
    )


@pytest.fixture
def booked_hotel(sample_guest: Guest, sample_room: Room) -> Hotel:
    hotel = Hotel()
    hotel.add_room(sample_room)
    hotel.register_guest(sample_guest)
    return hotel


@pytest.fixture
def sample_guest():
    return Guest(
        name="John Doe",
        email="john@example.com",
        phone_number="1234567890",
        document_type=DocumentType.PASSPORT,
        document_number="A12345",
    )


def test_add_valid_room(hotel: Hotel, sample_room: Room):
    hotel.add_room(sample_room)
    assert hotel.get_room(101) == sample_room


def test_add_duplicate_room_raises_error(hotel: Hotel, sample_room: Room):
    room2 = Room(
        room_number=101, room_type=RoomType.SINGLE, nightly_rate=Decimal("100.00")
    )
    hotel.add_room(sample_room)
    with pytest.raises(ConflictError):
        hotel.add_room(room2)


def test_get_nonexistent_room(hotel: Hotel):
    with pytest.raises(RoomNotFoundError):
        hotel.get_room(999)


def test_valid_register_guest(hotel: Hotel, sample_guest: Guest):
    hotel.register_guest(sample_guest)
    assert hotel.get_guest("PASSPORT-A12345") == sample_guest


def test_register_duplicate_guest(hotel: Hotel, sample_guest: Guest):
    hotel.register_guest(sample_guest)
    guest2 = Guest(
        name="John Doe",
        email="john@example.com",
        phone_number="1234567890",
        document_type=DocumentType.PASSPORT,
        document_number="A12345",
    )
    with pytest.raises(ConflictError):
        hotel.register_guest(guest2)


def test_get_nonexistent_guest(hotel: Hotel):
    with pytest.raises(NotFoundError):
        hotel.get_guest("PASSPORT-XYZ")


def test_list_all_guests(hotel: Hotel, sample_guest: Guest):
    guest2 = Guest(
        name="Jane Doe",
        email="jane@example.com",
        phone_number="0987654321",
        document_type=DocumentType.PASSPORT,
        document_number="B12345",
    )
    hotel.register_guest(sample_guest)
    hotel.register_guest(guest2)

    assert hotel.list_all_guests() == [sample_guest, guest2]


def test_list_all_rooms(hotel: Hotel, sample_room: Room):
    room2 = Room(
        room_number=102, room_type=RoomType.SINGLE, nightly_rate=Decimal("100.00")
    )
    hotel.add_room(sample_room)
    hotel.add_room(room2)
    assert hotel.list_all_rooms() == [sample_room, room2]


def test_hotel_generates_reservation_ids(hotel: Hotel):
    assert hotel._generate_reservation_id() == "R1"
    assert hotel._generate_reservation_id() == "R2"
    assert hotel._generate_reservation_id() == "R3"


def test_each_hotel_has_its_own_reservation_counter():
    hotel1 = Hotel()
    hotel2 = Hotel()

    assert hotel1._generate_reservation_id() == "R1"
    assert hotel1._generate_reservation_id() == "R2"

    assert hotel2._generate_reservation_id() == "R1"
    assert hotel2._generate_reservation_id() == "R2"


@pytest.fixture
def availability_hotel(booked_hotel: Hotel) -> Hotel:
    booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 6, 10),
        check_out=date(2026, 6, 15),
        today=date(2026, 1, 1),
    )
    return booked_hotel


@pytest.fixture
def confirmed_reservation(
    booked_hotel: Hotel,
) -> tuple[Hotel, Reservation]:
    reservation = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )
    return booked_hotel, reservation


ROOM_101_CASES = [
    pytest.param(date(2026, 6, 5), date(2026, 6, 12), False, id="overlaps_start"),
    pytest.param(date(2026, 6, 13), date(2026, 6, 20), False, id="overlaps_end"),
    pytest.param(date(2026, 6, 11), date(2026, 6, 14), False, id="inside_existing"),
    pytest.param(date(2026, 6, 8), date(2026, 6, 18), False, id="contains_existing"),
    pytest.param(date(2026, 6, 10), date(2026, 6, 15), False, id="identical_dates"),
    pytest.param(date(2026, 6, 5), date(2026, 6, 10), True, id="departs_on_arrival"),
    pytest.param(date(2026, 6, 15), date(2026, 6, 20), True, id="arrives_on_departure"),
    pytest.param(date(2026, 6, 1), date(2026, 6, 5), True, id="completely_before"),
    pytest.param(date(2026, 6, 16), date(2026, 6, 20), True, id="completely_after"),
]


@pytest.mark.parametrize("check_in, check_out, expected", ROOM_101_CASES)
def test_room_101_availability(
    availability_hotel: Hotel, check_in: date, check_out: date, expected: bool
):
    assert availability_hotel.is_room_available(101, check_in, check_out) is expected


def test_different_room_is_available(availability_hotel: Hotel) -> None:
    room_102 = Room(
        room_number=102,
        room_type=RoomType.SINGLE,
        nightly_rate=Decimal("100.00"),
    )
    availability_hotel.add_room(room_102)

    assert (
        availability_hotel.is_room_available(
            room_102.room_number, date(2026, 6, 10), date(2026, 6, 15)
        )
        is True
    )


def test_cancelled_reservation_does_not_block_room(availability_hotel: Hotel) -> None:
    availability_hotel.reservations[0].status = ReservationStatus.CANCELLED

    assert (
        availability_hotel.is_room_available(101, date(2026, 6, 10), date(2026, 6, 15))
        is True
    )


def test_is_room_available_nonexistent_room_raises_error(
    availability_hotel: Hotel,
) -> None:
    with pytest.raises(RoomNotFoundError):
        availability_hotel.is_room_available(
            room_number=999,
            check_in=date(2026, 12, 1),
            check_out=date(2026, 12, 5),
        )


@pytest.mark.parametrize(
    ("check_in", "check_out"),
    [
        (date(2026, 12, 5), date(2026, 12, 5)),
        (date(2026, 12, 10), date(2026, 12, 5)),
    ],
)
def test_is_room_available_invalid_date_range(
    availability_hotel: Hotel, check_in: date, check_out: date
) -> None:
    with pytest.raises(DataValidationError):
        availability_hotel.is_room_available(
            room_number=101,
            check_in=check_in,
            check_out=check_out,
        )


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (ReservationStatus.CHECKED_IN, False),
        (ReservationStatus.CHECKED_OUT, False),
        (ReservationStatus.CONFIRMED, False),
        (ReservationStatus.CANCELLED, True),
    ],
)
def test_is_room_available_by_reservation_status(
    availability_hotel: Hotel, status: ReservationStatus, expected: bool
) -> None:
    reservation = availability_hotel.reservations[0]
    reservation.status = status

    assert (
        availability_hotel.is_room_available(
            101,
            date(2026, 6, 10),
            date(2026, 6, 15),
        )
        is expected
    )


def test_nonexistent_guest(availability_hotel: Hotel) -> None:
    with pytest.raises(NotFoundError):
        availability_hotel.create_reservation(
            guest_id="nonexistent",
            room_number=101,
            check_in=date(2026, 1, 2),
            check_out=date(2026, 1, 3),
            today=date(2026, 1, 1),
        )


def test_nonexistent_room(availability_hotel: Hotel) -> None:
    with pytest.raises(RoomNotFoundError):
        availability_hotel.create_reservation(
            guest_id="PASSPORT-A12345",
            room_number=999,
            check_in=date(2026, 1, 2),
            check_out=date(2026, 1, 3),
            today=date(2026, 1, 1),
        )


def test_check_in_in_past(availability_hotel: Hotel) -> None:
    with pytest.raises(DataValidationError):
        availability_hotel.create_reservation(
            guest_id="PASSPORT-A12345",
            room_number=101,
            check_in=date(2025, 12, 31),
            check_out=date(2026, 1, 2),
            today=date(2026, 1, 1),
        )


def test_room_overlap(availability_hotel: Hotel) -> None:
    with pytest.raises(OverlapError):
        availability_hotel.create_reservation(
            guest_id="PASSPORT-A12345",
            room_number=101,
            check_in=date(2026, 6, 10),
            check_out=date(2026, 6, 15),
            today=date(2026, 6, 1),
        )


def test_create_reservation_success(booked_hotel) -> None:
    reservation = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )
    assert reservation.reservation_id == "R1"
    assert reservation.status == ReservationStatus.CONFIRMED
    assert reservation.total_cost == (booked_hotel.get_room(101).nightly_rate * 4)
    assert (
        booked_hotel.is_room_available(101, date(2026, 7, 1), date(2026, 7, 5)) is False
    )
    assert reservation in booked_hotel.reservations


def test_create_reservation_after_previous_reservation(booked_hotel) -> None:
    first_reservation = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 6),
        check_out=date(2026, 7, 10),
        today=date(2026, 7, 5),
    )
    assert first_reservation.reservation_id == "R1"

    with pytest.raises(OverlapError):
        booked_hotel.create_reservation(
            guest_id="PASSPORT-A12345",
            room_number=101,
            check_in=date(2026, 7, 8),
            check_out=date(2026, 7, 12),
            today=date(2026, 7, 5),
        )

    second_reservation = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 10),
        check_out=date(2026, 7, 15),
        today=date(2026, 7, 5),
    )
    assert second_reservation.reservation_id == "R2"


@pytest.mark.parametrize(
    "date_field",
    ["check_in", "check_out"],
)
@pytest.mark.parametrize(
    "invalid_date",
    [
        "2026-07-01",
        None,
        123,
        datetime(2026, 7, 1),
    ],
)
def test_create_reservation_invalid_date_type(booked_hotel, date_field, invalid_date):
    dates = {
        "check_in": date(2026, 7, 1),
        "check_out": date(2026, 7, 5),
    }
    dates[date_field] = invalid_date

    with pytest.raises(DataValidationError):
        booked_hotel.create_reservation(
            guest_id="PASSPORT-A12345",
            room_number=101,
            **dates,
            today=date(2026, 6, 30),
        )


def test_create_reservation_check_in_today(booked_hotel):
    reservation = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 6, 30),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    assert reservation.reservation_id == "R1"
    assert reservation.status == ReservationStatus.CONFIRMED


def test_get_reservation_by_id(booked_hotel):
    res = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )
    result = booked_hotel.get_reservation("R1")

    assert result is res


def test_get_nonexistent_reservation(booked_hotel):
    with pytest.raises(NotFoundError):
        booked_hotel.get_reservation("R999")


def test_get_correct_reservation_when_multiple_exist(booked_hotel):
    first = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    second = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 5),
        check_out=date(2026, 7, 8),
        today=date(2026, 6, 30),
    )

    assert booked_hotel.get_reservation("R2") is second
    assert booked_hotel.get_reservation("R1") is first


def test_cancel_reservation(booked_hotel):
    reservation = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    result = booked_hotel.cancel_reservation("R1")

    assert result is reservation
    assert reservation.status == ReservationStatus.CANCELLED


def test_cancel_already_cancelled_reservation(booked_hotel):
    booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    booked_hotel.cancel_reservation("R1")

    with pytest.raises(InvalidTransitionError):
        booked_hotel.cancel_reservation("R1")


def test_cancel_reservation_releases_room(booked_hotel):
    booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    booked_hotel.cancel_reservation("R1")

    new_reservation = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    assert new_reservation.reservation_id == "R2"
    assert new_reservation.status == ReservationStatus.CONFIRMED


def test_check_in_guest(booked_hotel):
    reservation = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    result = booked_hotel.check_in_guest("R1")

    assert result is reservation
    assert reservation.status == ReservationStatus.CHECKED_IN


def test_check_in_cancelled_reservation(booked_hotel):
    booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    booked_hotel.cancel_reservation("R1")

    with pytest.raises(InvalidTransitionError):
        booked_hotel.check_in_guest("R1")


def test_check_in_already_checked_in_reservation(booked_hotel):
    booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    booked_hotel.check_in_guest("R1")

    with pytest.raises(InvalidTransitionError):
        booked_hotel.check_in_guest("R1")


def test_check_out_guest(booked_hotel):
    reservation = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    booked_hotel.check_in_guest("R1")
    result = booked_hotel.check_out_guest("R1")

    assert result is reservation
    assert reservation.status == ReservationStatus.CHECKED_OUT


def test_check_out_without_check_in(booked_hotel):
    booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    with pytest.raises(InvalidTransitionError):
        booked_hotel.check_out_guest("R1")


def test_check_out_already_checked_out_reservation(booked_hotel):
    booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    booked_hotel.check_in_guest("R1")
    booked_hotel.check_out_guest("R1")

    with pytest.raises(InvalidTransitionError):
        booked_hotel.check_out_guest("R1")


VALID_TRANSITIONS = {
    (ReservationStatus.CONFIRMED, ReservationStatus.CHECKED_IN),
    (ReservationStatus.CONFIRMED, ReservationStatus.CANCELLED),
    (ReservationStatus.CHECKED_IN, ReservationStatus.CHECKED_OUT),
}


@pytest.mark.parametrize(
    ("current_status", "new_status"),
    [(current, new) for current in ReservationStatus for new in ReservationStatus],
)
def test_change_reservation_status_transitions(
    confirmed_reservation: tuple[Hotel, Reservation],
    current_status: ReservationStatus,
    new_status: ReservationStatus,
):
    hotel, reservation = confirmed_reservation
    reservation.status = current_status

    if (current_status, new_status) in VALID_TRANSITIONS:
        result = hotel._change_reservation_status(reservation, new_status)

        assert result.status == new_status
    else:
        with pytest.raises(InvalidTransitionError):
            hotel._change_reservation_status(reservation, new_status)

        assert reservation.status == current_status


@pytest.mark.parametrize(
    "method_name",
    [
        "cancel_reservation",
        "check_in_guest",
        "check_out_guest",
    ],
)
def test_reservation_lifecycle_nonexistent_id(
    booked_hotel: Hotel,
    method_name: str,
):
    method = getattr(booked_hotel, method_name)

    with pytest.raises(NotFoundError):
        method("R999")


@pytest.mark.parametrize("bad_id", [None, 123, 1.5, ["R1"]])
def test_get_reservation_invalid_id_type(booked_hotel, bad_id):
    with pytest.raises(DataValidationError, match="Reservation ID"):
        booked_hotel.get_reservation(bad_id)


def test_hotel_to_dict(booked_hotel: Hotel) -> None:
    booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    data = booked_hotel.to_dict()
    assert len(data["rooms"]) == 1
    assert len(data["guests"]) == 1
    assert len(data["reservations"]) == 1

    assert data["rooms"][0]["room_number"] == 101
    assert data["guests"][0]["document_number"] == "A12345"
    assert data["reservations"][0]["reservation_id"] == "R1"


def test_hotel_from_dict_restores_hotel(booked_hotel: Hotel) -> None:
    booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    data = booked_hotel.to_dict()
    restored = Hotel.from_dict(data)

    assert len(restored.list_all_rooms()) == 1
    assert len(restored.list_all_guests()) == 1
    assert len(restored.reservations) == 1

    reservation = restored.get_reservation("R1")

    assert reservation.guest is restored.get_guest("PASSPORT-A12345")
    assert reservation.room is restored.get_room(101)
    assert reservation.reservation_id == "R1"


def test_hotel_from_dict_restores_next_reservation_id(
    booked_hotel: Hotel,
) -> None:
    booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    restored = Hotel.from_dict(booked_hotel.to_dict())

    reservation = restored.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 5),
        check_out=date(2026, 7, 8),
        today=date(2026, 6, 30),
    )

    assert reservation.reservation_id == "R2"


@pytest.mark.parametrize(
    "reservation_id",
    ["X5", "R", "R0", "R01", "R²"],
)
def test_hotel_from_dict_rejects_invalid_reservation_id(
    reservation_id,
    confirmed_reservation,
):
    hotel, _ = confirmed_reservation
    data = hotel.to_dict()
    data["reservations"][0]["reservation_id"] = reservation_id

    with pytest.raises(DataValidationError):
        Hotel.from_dict(data)


def test_hotel_from_dict_rejects_non_dict():
    with pytest.raises(DataValidationError):
        Hotel.from_dict(None)


@pytest.mark.parametrize(
    "missing_key",
    ["rooms", "guests", "reservations"],
)
def test_hotel_from_dict_rejects_missing_key(
    booked_hotel: Hotel,
    missing_key: str,
):
    data = booked_hotel.to_dict()
    del data[missing_key]

    with pytest.raises(DataValidationError):
        Hotel.from_dict(data)


@pytest.mark.parametrize(
    "invalid_value",
    ["not a list", None, 123, {}],
)
@pytest.mark.parametrize(
    "key",
    ["rooms", "guests", "reservations"],
)
def test_hotel_from_dict_rejects_non_list_values(
    booked_hotel: Hotel,
    key: str,
    invalid_value,
):
    data = booked_hotel.to_dict()
    data[key] = invalid_value

    with pytest.raises(DataValidationError):
        Hotel.from_dict(data)


def test_hotel_from_dict_rejects_duplicate_rooms(
    booked_hotel: Hotel,
):
    data = booked_hotel.to_dict()
    data["rooms"].append(data["rooms"][0].copy())

    with pytest.raises(ConflictError):
        Hotel.from_dict(data)


def test_hotel_from_dict_rejects_duplicate_guests(
    booked_hotel: Hotel,
):
    data = booked_hotel.to_dict()
    data["guests"].append(data["guests"][0].copy())

    with pytest.raises(ConflictError):
        Hotel.from_dict(data)


def test_hotel_from_dict_rejects_duplicate_reservation_ids(
    confirmed_reservation,
):
    hotel, _ = confirmed_reservation
    data = hotel.to_dict()
    duplicate = data["reservations"][0].copy()
    data["reservations"].append(duplicate)

    with pytest.raises(ConflictError):
        Hotel.from_dict(data)


def test_hotel_from_dict_rejects_overlapping_active_reservations(
    confirmed_reservation,
):
    hotel, _ = confirmed_reservation
    data = hotel.to_dict()

    second_reservation = data["reservations"][0].copy()
    second_reservation["reservation_id"] = "R2"
    data["reservations"].append(second_reservation)

    with pytest.raises(OverlapError):
        Hotel.from_dict(data)


def test_hotel_from_dict_allows_overlapping_cancelled_reservations(
    confirmed_reservation,
):
    hotel, reservation = confirmed_reservation
    reservation.status = ReservationStatus.CANCELLED

    data = hotel.to_dict()
    second_reservation = data["reservations"][0].copy()
    second_reservation["reservation_id"] = "R2"
    data["reservations"].append(second_reservation)

    restored = Hotel.from_dict(data)

    assert len(restored.reservations) == 2


def test_hotel_from_dict_restores_empty_hotel():
    hotel = Hotel()

    restored = Hotel.from_dict(hotel.to_dict())

    assert restored.to_dict() == hotel.to_dict()
    assert restored.reservations == []


def test_hotel_from_dict_preserves_checked_in_status_and_rate_snapshot(
    confirmed_reservation,
):
    hotel, reservation = confirmed_reservation

    original_rate = reservation.nightly_rate_snapshot

    hotel.check_in_guest(reservation.reservation_id)

    reservation.room.nightly_rate = Decimal("150.00")
    restored = Hotel.from_dict(hotel.to_dict())

    restored_reservation = restored.get_reservation(reservation.reservation_id)

    assert restored_reservation.status is ReservationStatus.CHECKED_IN
    assert restored_reservation.nightly_rate_snapshot == original_rate
    assert restored_reservation.room.nightly_rate == Decimal("150.00")


def test_get_reservation_normalizes_id(booked_hotel: Hotel):
    reservation = booked_hotel.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2026, 7, 1),
        check_out=date(2026, 7, 5),
        today=date(2026, 6, 30),
    )

    assert booked_hotel.get_reservation("r1") is reservation
    assert booked_hotel.get_reservation(" R1 ") is reservation
