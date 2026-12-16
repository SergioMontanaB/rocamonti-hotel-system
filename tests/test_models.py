from datetime import date, datetime, timedelta
from decimal import Decimal

import pytest

from rocamonti.exceptions import DataValidationError
from rocamonti.models import (
    DocumentType,
    Guest,
    Reservation,
    ReservationStatus,
    Room,
    RoomType,
)

VALID_RATE = Decimal(150000)


def test_valid_room():
    room = Room(101, RoomType.SINGLE, VALID_RATE)
    assert room.room_number == 101
    assert room.nightly_rate == Decimal("150000.00")


@pytest.mark.parametrize("bad_number", [0, -1, "101", True, 1.5])
def test_invalid_room_number(bad_number):
    with pytest.raises(DataValidationError, match="Room number"):
        Room(bad_number, RoomType.SINGLE, VALID_RATE)


@pytest.mark.parametrize("bad_type", ["Single", None, 1])
def test_invalid_room_type(bad_type):
    with pytest.raises(DataValidationError, match="room type"):
        Room(101, bad_type, VALID_RATE)


@pytest.mark.parametrize(
    "bad_rate",
    [
        100.0,
        "100",
        Decimal(0),
        Decimal(-5),
        Decimal("0.004"),
        Decimal("NaN"),
        Decimal("Infinity"),
    ],
)
def test_invalid_rate(bad_rate):
    with pytest.raises(DataValidationError, match="rate"):
        Room(101, RoomType.SINGLE, bad_rate)


def test_rate_rounds_half_up():
    assert Room(101, RoomType.SINGLE, Decimal("100.005")).nightly_rate == Decimal(
        "100.01"
    )


def test_valid_guest():
    guest = Guest(
        "John Doe",
        "johndoe@example.com",
        "1234567890",
        DocumentType.PASSPORT,
        "A1234567",
    )
    assert guest.name == "John Doe"
    assert guest.email == "johndoe@example.com"
    assert guest.phone_number == "1234567890"
    assert guest.document_type == DocumentType.PASSPORT
    assert guest.document_number == "A1234567"


@pytest.mark.parametrize("bad_name", ["", " ", None, 123])
def test_invalid_guest_name(bad_name):
    with pytest.raises(DataValidationError, match="Name"):
        Guest(
            bad_name,
            email="johndoe@example.com",
            phone_number="1234567890",
            document_type=DocumentType.PASSPORT,
            document_number="A1234567",
        )


@pytest.mark.parametrize(
    "bad_email",
    [
        "",
        " ",
        None,
        123,
        "johndoe",
        "johndoe@",
        "@example.com",
        "johndoe@example",
        "johndoe@example.",
        "john doe@example.com",
        "a@b..c",
    ],
)
def test_invalid_guest_email(bad_email):
    with pytest.raises(DataValidationError, match="Email"):
        Guest(
            name="John Doe",
            email=bad_email,
            phone_number="1234567890",
            document_type=DocumentType.PASSPORT,
            document_number="A1234567",
        )


@pytest.mark.parametrize("bad_phone", ["", " ", None, 123, "123456", "abc-def-ghij"])
def test_invalid_guest_phone(bad_phone):
    with pytest.raises(DataValidationError, match="Phone number"):
        Guest(
            name="John Doe",
            email="johndoe@example.com",
            phone_number=bad_phone,
            document_type=DocumentType.PASSPORT,
            document_number="A1234567",
        )


@pytest.mark.parametrize("bad_document_type", [None, "Passport", 123, "", " "])
def test_invalid_guest_document_type(bad_document_type):
    with pytest.raises(DataValidationError, match="document type"):
        Guest(
            name="John Doe",
            email="johndoe@example.com",
            phone_number="1234567890",
            document_type=bad_document_type,
            document_number="A1234567",
        )


@pytest.mark.parametrize("bad_document_number", ["", " ", None, 123])
def test_invalid_guest_document_number(bad_document_number):
    with pytest.raises(DataValidationError, match="Document number"):
        Guest(
            name="John Doe",
            email="johndoe@example.com",
            phone_number="1234567890",
            document_type=DocumentType.PASSPORT,
            document_number=bad_document_number,
        )


@pytest.mark.parametrize(
    "email, raw_phone, expected_clean_phone",
    [
        ("nombre.apellido+tag@dominio.co", "+573001234567", "+573001234567"),
        ("user123@sub.domain.org", "+1-800-555-0199", "+18005550199"),
        ("test@example.com", "(123) 456-7890", "1234567890"),
    ],
)
def test_valid_guest_special_formats(email, raw_phone, expected_clean_phone):
    guest = Guest(
        name="Jane Doe",
        email=email,
        phone_number=raw_phone,
        document_type=DocumentType.COLOMBIAN_ID_CARD,
        document_number="A1234567",
    )
    assert guest.email == email.lower()
    assert guest.phone_number == expected_clean_phone


def test_actual_phone_format():
    guest = Guest(
        name="Jane Doe",
        email="jane@example.com",
        phone_number="310 762 8219",
        document_type=DocumentType.COLOMBIAN_ID_CARD,
        document_number="A1234567",
    )
    assert guest.phone_number == "3107628219"


def test_guest_normalization():
    guest = Guest(
        name=" John Doe ",
        email="John.Doe@Example.com",
        phone_number=" 123-456-7890 ",
        document_type=DocumentType.PASSPORT,
        document_number=" a1234567 ",
    )
    assert guest.name == "John Doe"
    assert guest.email == "john.doe@example.com"
    assert guest.phone_number == "1234567890"
    assert guest.document_number == "A1234567"


def test_guest_id_property():
    guest = Guest(
        name="John Doe",
        email="johndoe@example.com",
        phone_number="1234567890",
        document_type=DocumentType.PASSPORT,
        document_number="A1234567",
    )
    assert guest.guest_id == "PASSPORT-A1234567"


@pytest.fixture
def sample_guest():
    return Guest(
        "John Doe",
        "johndoe@example.com",
        "1234567890",
        DocumentType.PASSPORT,
        "A1234567",
    )


@pytest.fixture
def sample_room():
    return Room(101, RoomType.SINGLE, Decimal("150000.00"))


def test_valid_reservation(sample_guest, sample_room):
    check_in = date.today() + timedelta(days=1)
    check_out = check_in + timedelta(days=2)
    res = Reservation(sample_guest, sample_room, check_in, check_out)

    assert res.guest == sample_guest
    assert res.room == sample_room
    assert res.nights == 2
    assert res.total_cost == Decimal("300000.00")
    assert res.status == ReservationStatus.CONFIRMED


def test_equal_dates(sample_guest, sample_room):
    check_in = date.today()
    check_out = check_in
    with pytest.raises(DataValidationError):
        Reservation(sample_guest, sample_room, check_in, check_out)


def test_check_out_before_check_in(sample_guest, sample_room):
    check_in = date.today()
    check_out = check_in - timedelta(days=1)
    with pytest.raises(DataValidationError):
        Reservation(sample_guest, sample_room, check_in, check_out)


@pytest.mark.parametrize(
    "bad_check_in, bad_check_out",
    [
        ("2024-01-01", "2024-01-02"),
        (123, 456),
        (None, None),
        ("2024-01-01", None),
        (datetime.now(), datetime.now() + timedelta(days=1)),
    ],
)
def test_bad_date(sample_guest, sample_room, bad_check_in, bad_check_out):
    with pytest.raises(DataValidationError):
        Reservation(sample_guest, sample_room, bad_check_in, bad_check_out)


def test_one_night_reservation(sample_guest, sample_room):
    check_in = date.today() + timedelta(days=1)
    check_out = check_in + timedelta(days=1)
    res = Reservation(sample_guest, sample_room, check_in, check_out)

    assert res.status == ReservationStatus.CONFIRMED
    assert res.nights == 1
    assert res.total_cost == sample_room.nightly_rate


@pytest.mark.parametrize("bad_guest", [None, "NotAGuest", 123])
def test_bad_guest(sample_room, bad_guest):
    with pytest.raises(DataValidationError):
        Reservation(
            bad_guest, sample_room, date.today(), date.today() + timedelta(days=1)
        )


@pytest.mark.parametrize("bad_room", [None, "NotARoom", 123])
def test_bad_room(sample_guest, bad_room):
    with pytest.raises(DataValidationError):
        Reservation(
            sample_guest, bad_room, date.today(), date.today() + timedelta(days=1)
        )


@pytest.mark.parametrize("bad_status", [None, "NotAStatus", 123])
def test_bad_status(sample_guest, sample_room, bad_status):
    with pytest.raises(DataValidationError):
        Reservation(
            sample_guest,
            sample_room,
            date.today(),
            date.today() + timedelta(days=1),
            status=bad_status,
        )


def test_reservation_rate_snapshot(sample_guest, sample_room):
    check_in = date.today()
    check_out = check_in + timedelta(days=2)
    res = Reservation(sample_guest, sample_room, check_in, check_out)

    assert res.total_cost == Decimal("300000.00")
    sample_room.nightly_rate = Decimal("100000.00")
    assert res.total_cost == Decimal("300000.00")


@pytest.mark.parametrize("nights", [1, 2, 3])
def test_total_cost_nights(sample_guest, sample_room, nights):
    check_in = date.today()
    check_out = check_in + timedelta(days=nights)
    res = Reservation(sample_guest, sample_room, check_in, check_out)
    assert res.nights == nights
    assert res.total_cost == sample_room.nightly_rate * nights


def test_reservation_without_id(sample_guest, sample_room):
    res = Reservation(
        sample_guest,
        sample_room,
        date.today(),
        date.today() + timedelta(days=1),
    )

    assert res.reservation_id is None


def test_reservation_id_normalization(sample_guest, sample_room):
    res = Reservation(
        sample_guest,
        sample_room,
        date.today(),
        date.today() + timedelta(days=1),
        reservation_id="  r-99  ",
    )
    assert res.reservation_id == "R-99"


@pytest.mark.parametrize("bad_id", [True, "", "   ", 123])
def test_bad_reservation_id(sample_guest, sample_room, bad_id):
    with pytest.raises(DataValidationError):
        Reservation(
            sample_guest,
            sample_room,
            date.today(),
            date.today() + timedelta(days=1),
            reservation_id=bad_id,
        )


def test_reservation_is_read_only(sample_guest, sample_room):
    res = Reservation(
        sample_guest,
        sample_room,
        date.today(),
        date.today() + timedelta(days=1),
        reservation_id="R1",
    )

    with pytest.raises(AttributeError):
        res.reservation_id = "R100"
    assert res.reservation_id == "R1"


def test_room_to_dict(sample_room):
    data = sample_room.to_dict()

    assert data == {
        "room_number": 101,
        "room_type": "SINGLE",
        "nightly_rate": "150000.00",
    }


def test_room_from_dict(sample_room):
    data = sample_room.to_dict()

    room = Room.from_dict(data)

    assert isinstance(room, Room)
    assert room.room_number == sample_room.room_number
    assert room.room_type == sample_room.room_type
    assert room.nightly_rate == sample_room.nightly_rate


@pytest.mark.parametrize(
    "data",
    [
        {
            "room_number": 0,
            "room_type": "SINGLE",
            "nightly_rate": "100.00",
        },
        {
            "room_number": 101,
            "room_type": "INVALID",
            "nightly_rate": "100.00",
        },
        {
            "room_number": 101,
            "room_type": "SINGLE",
            "nightly_rate": "invalid",
        },
        {
            "room_number": 101,
            "room_type": "SINGLE",
            "nightly_rate": "0.00",
        },
        {
            "room_number": 101,
            "nightly_rate": "100.00",
        },
        None,
        [],
    ],
)
def test_room_from_dict_invalid_data(data):
    with pytest.raises(DataValidationError):
        Room.from_dict(data)


def test_guest_to_dict(sample_guest):
    data = sample_guest.to_dict()

    assert data == {
        "name": sample_guest.name,
        "email": sample_guest.email,
        "phone_number": sample_guest.phone_number,
        "document_type": sample_guest.document_type.name,
        "document_number": sample_guest.document_number,
    }


def test_guest_from_dict(sample_guest):
    data = sample_guest.to_dict()

    guest = Guest.from_dict(data)

    assert isinstance(guest, Guest)
    assert guest.name == sample_guest.name
    assert guest.email == sample_guest.email
    assert guest.phone_number == sample_guest.phone_number
    assert guest.document_type == sample_guest.document_type
    assert guest.document_number == sample_guest.document_number
    assert guest.guest_id == sample_guest.guest_id


@pytest.mark.parametrize(
    "data",
    [
        {
            "name": "",
            "email": "john@example.com",
            "phone_number": "+573001234567",
            "document_type": "COLOMBIAN_ID_CARD",
            "document_number": "123456789",
        },
        {
            "name": "John Doe",
            "email": "invalid-email",
            "phone_number": "+573001234567",
            "document_type": "COLOMBIAN_ID_CARD",
            "document_number": "123456789",
        },
        {
            "name": "John Doe",
            "email": "john@example.com",
            "phone_number": "+573001234567",
            "document_type": "INVALID",
            "document_number": "123456789",
        },
        {
            "name": "John Doe",
            "email": "john@example.com",
            "phone_number": "+573001234567",
            "document_type": "COLOMBIAN_ID_CARD",
            "document_number": "",
        },
        {
            "name": "John Doe",
            "email": "john@example.com",
            "phone_number": "+573001234567",
            "document_number": "123456789",
        },
        None,
        [],
    ],
)
def test_guest_from_dict_invalid_data(data):
    with pytest.raises(DataValidationError):
        Guest.from_dict(data)


def test_reservation_to_dict(sample_guest, sample_room):
    check_in = date(2026, 7, 1)
    check_out = date(2026, 7, 3)

    reservation = Reservation(
        sample_guest,
        sample_room,
        check_in,
        check_out,
        reservation_id="R1",
    )

    data = reservation.to_dict()
    assert data == {
        "reservation_id": "R1",
        "guest_id": sample_guest.guest_id,
        "room_number": sample_room.room_number,
        "check_in": "2026-07-01",
        "check_out": "2026-07-03",
        "status": "CONFIRMED",
        "nightly_rate_snapshot": "150000.00",
    }


def test_reservation_rate_snapshot_serialization(sample_guest, sample_room):
    reservation = Reservation(
        sample_guest,
        sample_room,
        date(2026, 7, 1),
        date(2026, 7, 3),
        reservation_id="R1",
    )

    sample_room.nightly_rate = Decimal("200000.00")

    data = reservation.to_dict()
    assert data["nightly_rate_snapshot"] == "150000.00"

    guests = {sample_guest.guest_id: sample_guest}
    rooms = {sample_room.room_number: sample_room}

    restored = Reservation.from_dict(data, guests, rooms)

    assert restored.total_cost == Decimal("300000.00")
    assert restored._nightly_rate_snapshot == Decimal("150000.00")


def test_reservation_from_dict_missing_key(sample_guest, sample_room):
    data = {
        "guest_id": sample_guest.guest_id,
        "room_number": sample_room.room_number,
        "check_in": "2026-07-01",
        "check_out": "2026-07-03",
        "status": "CONFIRMED",
        "nightly_rate_snapshot": "150000.00",
    }

    guests = {sample_guest.guest_id: sample_guest}
    rooms = {sample_room.room_number: sample_room}

    with pytest.raises(DataValidationError):
        Reservation.from_dict(data, guests, rooms)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("check_in", "2026-02-30"),
        ("status", "INVALID"),
    ],
)
def test_reservation_from_dict_invalid_values(sample_guest, sample_room, field, value):
    data = {
        "reservation_id": "R1",
        "guest_id": sample_guest.guest_id,
        "room_number": sample_room.room_number,
        "check_in": "2026-07-01",
        "check_out": "2026-07-03",
        "status": "CONFIRMED",
        "nightly_rate_snapshot": "150000.00",
    }

    data[field] = value

    guests = {sample_guest.guest_id: sample_guest}
    rooms = {sample_room.room_number: sample_room}

    with pytest.raises(DataValidationError):
        Reservation.from_dict(data, guests, rooms)


@pytest.mark.parametrize(
    "nightly_rate",
    [
        150000.00,
        "-150000.00",
        "0.00",
    ],
)
def test_reservation_from_dict_invalid_nightly_rate(
    sample_guest, sample_room, nightly_rate
):
    data = {
        "reservation_id": "R1",
        "guest_id": sample_guest.guest_id,
        "room_number": sample_room.room_number,
        "check_in": "2026-07-01",
        "check_out": "2026-07-03",
        "status": "CONFIRMED",
        "nightly_rate_snapshot": nightly_rate,
    }

    guests = {sample_guest.guest_id: sample_guest}
    rooms = {sample_room.room_number: sample_room}

    with pytest.raises(DataValidationError):
        Reservation.from_dict(data, guests, rooms)


def test_reservation_from_dict_unknown_guest(sample_guest, sample_room):
    data = {
        "reservation_id": "R1",
        "guest_id": sample_guest.guest_id,
        "room_number": sample_room.room_number,
        "check_in": "2026-07-01",
        "check_out": "2026-07-03",
        "status": "CONFIRMED",
        "nightly_rate_snapshot": "150000.00",
    }

    rooms = {sample_room.room_number: sample_room}
    with pytest.raises(DataValidationError):
        Reservation.from_dict(data, {}, rooms)


def test_reservation_from_dict_unknown_room(sample_guest, sample_room):
    data = {
        "reservation_id": "R1",
        "guest_id": sample_guest.guest_id,
        "room_number": sample_room.room_number,
        "check_in": "2026-07-01",
        "check_out": "2026-07-03",
        "status": "CONFIRMED",
        "nightly_rate_snapshot": "150000.00",
    }

    guests = {sample_guest.guest_id: sample_guest}
    with pytest.raises(DataValidationError):
        Reservation.from_dict(data, guests, {})
