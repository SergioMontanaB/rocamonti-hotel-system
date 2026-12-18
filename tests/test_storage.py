import json
from datetime import date
from decimal import Decimal

import pytest

from rocamonti.exceptions import StorageError
from rocamonti.hotel import Hotel
from rocamonti.models import DocumentType, Guest, Room, RoomType
from rocamonti.storage import load_hotel, save_hotel


@pytest.fixture
def sample_hotel() -> Hotel:
    hotel = Hotel()

    room = Room(
        room_number=101,
        room_type=RoomType.SINGLE,
        nightly_rate=Decimal("150000.00"),
    )
    guest = Guest(
        name="John Doe",
        email="john@example.com",
        phone_number="1234567890",
        document_type=DocumentType.PASSPORT,
        document_number="A12345",
    )

    hotel.add_room(room)
    hotel.register_guest(guest)

    hotel.create_reservation(
        guest_id=guest.guest_id,
        room_number=101,
        check_in=date(2027, 1, 1),
        check_out=date(2027, 1, 5),
        today=date(2026, 12, 18),
    )

    room.nightly_rate = Decimal("175000.00")

    return hotel


def test_save_hotel_writes_version_and_hotel_data(
    tmp_path,
    sample_hotel: Hotel,
):
    file_path = tmp_path / "hotel.json"

    save_hotel(sample_hotel, file_path)

    assert file_path.exists()

    data = json.loads(file_path.read_text(encoding="utf-8"))

    assert data["version"] == 1
    assert data["rooms"] == sample_hotel.to_dict()["rooms"]
    assert data["guests"] == sample_hotel.to_dict()["guests"]
    assert data["reservations"] == sample_hotel.to_dict()["reservations"]


def test_load_hotel_restores_saved_hotel(
    tmp_path,
    sample_hotel: Hotel,
):
    file_path = tmp_path / "hotel.json"
    save_hotel(sample_hotel, file_path)

    restored = load_hotel(file_path)

    assert restored.to_dict() == sample_hotel.to_dict()

    reservation = restored.get_reservation("R1")

    assert reservation.guest is restored.get_guest("PASSPORT-A12345")
    assert reservation.room is restored.get_room(101)
    assert reservation.nightly_rate_snapshot == Decimal("150000.00")
    assert reservation.room.nightly_rate == Decimal("175000.00")

    next_reservation = restored.create_reservation(
        guest_id="PASSPORT-A12345",
        room_number=101,
        check_in=date(2027, 2, 1),
        check_out=date(2027, 2, 5),
        today=date(2026, 12, 18),
    )

    assert next_reservation.reservation_id == "R2"


def test_load_hotel_returns_empty_hotel_when_file_does_not_exist(
    tmp_path,
):
    file_path = tmp_path / "missing.json"

    restored = load_hotel(file_path)

    assert restored.to_dict() == {
        "rooms": [],
        "guests": [],
        "reservations": [],
    }


def test_load_hotel_raises_storage_error_for_empty_file(tmp_path):
    file_path = tmp_path / "hotel.json"
    file_path.write_text("", encoding="utf-8")

    with pytest.raises(StorageError):
        load_hotel(file_path)


def test_load_hotel_raises_storage_error_for_malformed_json(tmp_path):
    file_path = tmp_path / "hotel.json"
    file_path.write_text("{invalid json", encoding="utf-8")

    with pytest.raises(StorageError):
        load_hotel(file_path)


@pytest.mark.parametrize(
    "version",
    [None, 2, 0, "1", True],
)
def test_load_hotel_rejects_unsupported_or_missing_version(
    tmp_path,
    sample_hotel,
    version,
):
    file_path = tmp_path / "hotel.json"

    data = {
        "version": 1,
        **sample_hotel.to_dict(),
    }

    if version is None:
        del data["version"]
    else:
        data["version"] = version

    file_path.write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    with pytest.raises(StorageError):
        load_hotel(file_path)


def test_load_hotel_rejects_missing_required_key(
    tmp_path,
    sample_hotel,
):
    file_path = tmp_path / "hotel.json"
    data = {
        "version": 1,
        **sample_hotel.to_dict(),
    }
    del data["rooms"]

    file_path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(StorageError):
        load_hotel(file_path)


def test_load_hotel_rejects_invalid_room_data(
    tmp_path,
    sample_hotel,
):
    file_path = tmp_path / "hotel.json"
    data = {
        "version": 1,
        **sample_hotel.to_dict(),
    }
    data["rooms"][0]["nightly_rate"] = "invalid"

    file_path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(StorageError):
        load_hotel(file_path)


def test_load_hotel_rejects_unknown_guest_reference(
    tmp_path,
    sample_hotel,
):
    file_path = tmp_path / "hotel.json"
    data = {
        "version": 1,
        **sample_hotel.to_dict(),
    }
    data["reservations"][0]["guest_id"] = "UNKNOWN"

    file_path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(StorageError):
        load_hotel(file_path)


def test_load_hotel_rejects_unknown_room_reference(
    tmp_path,
    sample_hotel,
):
    file_path = tmp_path / "hotel.json"
    data = {
        "version": 1,
        **sample_hotel.to_dict(),
    }
    data["reservations"][0]["room_number"] = 999

    file_path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(StorageError):
        load_hotel(file_path)


def test_load_hotel_rejects_duplicate_rooms(
    tmp_path,
    sample_hotel,
):
    file_path = tmp_path / "hotel.json"
    data = {
        "version": 1,
        **sample_hotel.to_dict(),
    }
    data["rooms"].append(data["rooms"][0].copy())

    file_path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(StorageError):
        load_hotel(file_path)


def test_load_hotel_rejects_duplicate_guests(
    tmp_path,
    sample_hotel,
):
    file_path = tmp_path / "hotel.json"
    data = {
        "version": 1,
        **sample_hotel.to_dict(),
    }
    data["guests"].append(data["guests"][0].copy())

    file_path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(StorageError):
        load_hotel(file_path)


def test_load_hotel_rejects_duplicate_reservation_ids(
    tmp_path,
    sample_hotel,
):
    file_path = tmp_path / "hotel.json"
    data = {
        "version": 1,
        **sample_hotel.to_dict(),
    }
    data["reservations"].append(data["reservations"][0].copy())

    file_path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(StorageError):
        load_hotel(file_path)
