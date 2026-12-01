from datetime import date, datetime

from .exceptions import (
    ConflictError,
    DataValidationError,
    InvalidTransitionError,
    NotFoundError,
    OverlapError,
    RoomNotFoundError,
)
from .models import Guest, Reservation, ReservationStatus, Room


class Hotel:
    def __init__(self) -> None:
        self._rooms: dict[int, Room] = {}
        self._guests: dict[str, Guest] = {}
        self._reservations: list[Reservation] = []
        self._next_id = 1

    @property
    def reservations(self) -> list[Reservation]:
        return self._reservations.copy()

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
        for reservation in self._reservations:
            if reservation.reservation_id == reservation_id:
                return reservation

        raise NotFoundError(
            f"Reservation with ID '{reservation_id}' not found."
    )

    def cancel_reservation(self, reservation_id: str) -> Reservation:
        reservation = self.get_reservation(reservation_id)

        if reservation.status != ReservationStatus.CONFIRMED:
            raise InvalidTransitionError(
                f"Cannot cancel reservation '{reservation_id}' "
                 f"with status '{reservation.status.value}'."
            )

        reservation.status = ReservationStatus.CANCELLED

        return reservation

    def check_in_guest(self, reservation_id: str) -> Reservation:
        reservation = self.get_reservation(reservation_id)

        if reservation.status != ReservationStatus.CONFIRMED:
            raise InvalidTransitionError(
            f"Cannot check in reservation '{reservation_id}' "
            f"with status '{reservation.status.value}'."
        )

        reservation.status = ReservationStatus.CHECKED_IN

        return reservation

    def check_out_guest(self, reservation_id: str) -> Reservation:
        reservation = self.get_reservation(reservation_id)

        if reservation.status != ReservationStatus.CHECKED_IN:
            raise InvalidTransitionError(
            f"Cannot check out reservation '{reservation_id}' "
            f"with status '{reservation.status.value}'."
        )

        reservation.status = ReservationStatus.CHECKED_OUT

        return reservation 