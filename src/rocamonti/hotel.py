import re
from datetime import date, datetime
from typing import Any

from .exceptions import (
    ConflictError,
    DataValidationError,
    InvalidTransitionError,
    NotFoundError,
    OverlapError,
    RoomNotFoundError,
)
from .models import ALLOWED_TRANSITIONS, Guest, Reservation, ReservationStatus, Room


class Hotel:
    def __init__(self) -> None:
        self._rooms: dict[int, Room] = {}
        self._guests: dict[str, Guest] = {}
        self._reservations: list[Reservation] = []
        self._next_id = 1

    @property
    def reservations(self) -> list[Reservation]:
        return self._reservations.copy()

    def to_dict(self) -> dict[str, Any]:
        return {
            "rooms": [room.to_dict() for room in self._rooms.values()],
            "guests": [guest.to_dict() for guest in self._guests.values()],
            "reservations": [
                reservation.to_dict() for reservation in self._reservations
            ],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Hotel:
        if not isinstance(data, dict):
            raise DataValidationError("Hotel data must be a dictionary.")

        try:
            rooms_data = data["rooms"]
            guests_data = data["guests"]
            reservations_data = data["reservations"]

            if not all(
                isinstance(items, list)
                for items in (rooms_data, guests_data, reservations_data)
            ):
                raise DataValidationError(
                    "Rooms, guests and reservations must be lists."
                )

            hotel = cls()

            for room_data in rooms_data:
                hotel.add_room(Room.from_dict(room_data))

            for guest_data in guests_data:
                hotel.register_guest(Guest.from_dict(guest_data))

            for reservation_data in reservations_data:
                reservation = Reservation.from_dict(
                    reservation_data,
                    hotel._guests,
                    hotel._rooms,
                )
                hotel._add_existing_reservation(reservation)

            reservation_numbers = [
                int(reservation.reservation_id[1:])
                for reservation in hotel._reservations
                if reservation.reservation_id is not None
                and reservation.reservation_id.startswith("R")
                and reservation.reservation_id[1:].isdigit()
            ]

            hotel._next_id = max(reservation_numbers, default=0) + 1

            return hotel

        except (KeyError, TypeError, ValueError) as exc:
            raise DataValidationError("Invalid hotel data.") from exc

    def _add_existing_reservation(self, reservation: Reservation) -> None:
        reservation_id = reservation.reservation_id

        if not isinstance(reservation_id, str) or not re.fullmatch(
            r"R[1-9]\d*", reservation_id
        ):
            raise DataValidationError(
                "Reservation ID must follow the format R<number>."
            )

        if any(
            existing.reservation_id == reservation_id for existing in self._reservations
        ):
            raise ConflictError(f"Reservation {reservation_id} already exists.")

        if (
            reservation.status is not ReservationStatus.CANCELLED
            and not self.is_room_available(
                reservation.room.room_number,
                reservation.check_in,
                reservation.check_out,
            )
        ):
            raise OverlapError("Room is not available for these dates.")

        self._reservations.append(reservation)

    def add_room(self, room: Room) -> Room:
        if room.room_number in self._rooms:
            raise ConflictError(f"Room {room.room_number} exists")
        self._rooms[room.room_number] = room
        return room

    def get_room(self, number: int) -> Room:
        if number not in self._rooms:
            raise RoomNotFoundError(f"Room {number} not found")
        return self._rooms[number]

    def register_guest(self, guest: Guest) -> Guest:
        if guest.guest_id in self._guests:
            raise ConflictError(f"Guest {guest.guest_id} already exists")
        self._guests[guest.guest_id] = guest
        return self._guests[guest.guest_id]

    def get_guest(self, guest_id: str) -> Guest:
        if guest_id not in self._guests:
            raise NotFoundError(f"Guest {guest_id} not found")
        return self._guests[guest_id]

    def list_all_guests(self) -> list[Guest]:
        return list(self._guests.values())

    def list_all_rooms(self) -> list[Room]:
        return list(self._rooms.values())

    def _generate_reservation_id(self) -> str:
        reservation_id = f"R{self._next_id}"
        self._next_id += 1
        return reservation_id

    def is_room_available(
        self, room_number: int, check_in: date, check_out: date
    ) -> bool:
        if check_in >= check_out:
            raise DataValidationError("Check-in must be before check-out")

        self.get_room(room_number)
        for r in self._reservations:
            if (
                r.room.room_number == room_number
                and r.status != ReservationStatus.CANCELLED
                and check_in < r.check_out
                and r.check_in < check_out
            ):
                return False
        return True

    def create_reservation(
        self,
        guest_id: str,
        room_number: int,
        check_in: date,
        check_out: date,
        today: date | None = None,
    ) -> Reservation:
        guest = self.get_guest(guest_id)
        room = self.get_room(room_number)

        if not isinstance(check_in, date) or isinstance(check_in, datetime):
            raise DataValidationError("Check-in must be a date")

        if not isinstance(check_out, date) or isinstance(check_out, datetime):
            raise DataValidationError("Check-out must be a date")

        if today is None:
            today = date.today()

        if check_in < today:
            raise DataValidationError("Check-in cannot be in the past")

        if not self.is_room_available(room_number, check_in, check_out):
            raise OverlapError("Room is not available for these dates")

        reservation = Reservation(
            guest,
            room,
            check_in,
            check_out,
            reservation_id=self._generate_reservation_id(),
        )

        self._reservations.append(reservation)
        return reservation

    def get_reservation(self, reservation_id: str) -> Reservation:
        if not isinstance(reservation_id, str):
            raise DataValidationError("Reservation ID must be a string.")

        normalized_id = reservation_id.strip().upper()

        for reservation in self._reservations:
            if reservation.reservation_id == normalized_id:
                return reservation

        raise NotFoundError(f"Reservation with ID '{normalized_id}' not found.")

    def _change_reservation_status(
        self,
        reservation: Reservation,
        new_status: ReservationStatus,
    ) -> Reservation:
        if new_status not in ALLOWED_TRANSITIONS[reservation.status]:
            raise InvalidTransitionError(
                f"Cannot change reservation '{reservation.reservation_id}' "
                f"from '{reservation.status.value}' to '{new_status.value}'."
            )

        reservation.status = new_status
        return reservation

    def cancel_reservation(self, reservation_id: str) -> Reservation:
        reservation = self.get_reservation(reservation_id)
        return self._change_reservation_status(
            reservation,
            ReservationStatus.CANCELLED,
        )

    def check_in_guest(self, reservation_id: str) -> Reservation:
        reservation = self.get_reservation(reservation_id)
        return self._change_reservation_status(
            reservation,
            ReservationStatus.CHECKED_IN,
        )

    def check_out_guest(self, reservation_id: str) -> Reservation:
        reservation = self.get_reservation(reservation_id)
        return self._change_reservation_status(
            reservation,
            ReservationStatus.CHECKED_OUT,
        )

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
