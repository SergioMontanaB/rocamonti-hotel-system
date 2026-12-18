import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from enum import Enum
from typing import Any

from .exceptions import DataValidationError


class ReservationStatus(Enum):
    CONFIRMED = "Confirmed"
    CANCELLED = "Cancelled"
    CHECKED_IN = "Checked In"
    CHECKED_OUT = "Checked Out"


class RoomType(Enum):
    SINGLE = "Single"
    DOUBLE = "Double"
    APARTMENT = "Apartment"
    FAMILY = "Family"


EMAIL_REGEX = r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+"
PHONE_REGEX = r"\+?[0-9]{7,15}"


class Room:
    def __init__(
        self, room_number: int, room_type: RoomType, nightly_rate: Decimal
    ) -> None:

        if not isinstance(room_number, int) or isinstance(room_number, bool):
            raise DataValidationError("Room number must be an integer.")
        if room_number <= 0:
            raise DataValidationError("Room number must be positive.")
        if not isinstance(room_type, RoomType):
            raise DataValidationError("Invalid room type.")
        if not isinstance(nightly_rate, Decimal):
            raise DataValidationError("Nightly rate must be a Decimal.")
        if not nightly_rate.is_finite():
            raise DataValidationError("Nightly rate must be a finite number.")

        rate = nightly_rate.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if rate <= 0:
            raise DataValidationError("Nightly rate must be positive.")

        self.room_number = room_number
        self.room_type = room_type
        self.nightly_rate = rate

    def to_dict(self) -> dict[str, Any]:
        return {
            "room_number": self.room_number,
            "room_type": self.room_type.name,
            "nightly_rate": str(self.nightly_rate),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Room:
        try:
            room_number = data["room_number"]
            room_type = RoomType[data["room_type"]]

            if not isinstance(data["nightly_rate"], str):
                raise DataValidationError("Nightly rate must be stored as a string.")

            nightly_rate = Decimal(data["nightly_rate"])
        except (KeyError, TypeError, ValueError, InvalidOperation) as error:
            raise DataValidationError("Invalid room data.") from error
        return cls(room_number, room_type, nightly_rate)


class DocumentType(Enum):
    PASSPORT = "Passport"
    COLOMBIAN_ID_CARD = "ID Card"


class Guest:
    def __init__(
        self,
        name: str,
        email: str,
        phone_number: str,
        document_type: DocumentType,
        document_number: str,
    ) -> None:
        if not isinstance(name, str) or not name.strip():
            raise DataValidationError("Name must be a non-empty string.")

        if not isinstance(email, str) or not re.fullmatch(EMAIL_REGEX, email.strip()):
            raise DataValidationError("Email must be a valid email address.")

        if not isinstance(phone_number, str):
            raise DataValidationError("Phone number must have a valid format.")
        cleaned_phone = re.sub(r"[ \.\-\(\)]", "", phone_number).strip()
        if not re.fullmatch(PHONE_REGEX, cleaned_phone):
            raise DataValidationError("Phone number must have a valid format.")

        if not isinstance(document_type, DocumentType):
            raise DataValidationError("Invalid document type.")

        if not isinstance(document_number, str) or not document_number.strip():
            raise DataValidationError("Document number must be a non-empty string.")

        self.name = name.strip()
        self.email = email.strip().lower()
        self.phone_number = cleaned_phone.strip()
        self.document_type = document_type
        self.document_number = document_number.strip().upper()

    @property
    def guest_id(self) -> str:
        return f"{self.document_type.name}-{self.document_number}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "email": self.email,
            "phone_number": self.phone_number,
            "document_type": self.document_type.name,
            "document_number": self.document_number,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Guest:
        try:
            document_type = DocumentType[data["document_type"]]
            name = data["name"]
            email = data["email"]
            phone_number = data["phone_number"]
            document_number = data["document_number"]

        except (KeyError, TypeError, ValueError) as error:
            raise DataValidationError("Invalid guest data.") from error

        return cls(
            name=name,
            email=email,
            phone_number=phone_number,
            document_type=document_type,
            document_number=document_number,
        )


class Reservation:
    def __init__(
        self,
        guest: Guest,
        room: Room,
        check_in: date,
        check_out: date,
        status: ReservationStatus = ReservationStatus.CONFIRMED,
        reservation_id: str | None = None,
        nightly_rate_snapshot: Decimal | None = None,
    ) -> None:
        if not isinstance(guest, Guest):
            raise DataValidationError("Guest must be a valid Guest instance.")
        if not isinstance(room, Room):
            raise DataValidationError("Room must be a valid Room instance.")
        if not isinstance(check_in, date) or isinstance(check_in, datetime):
            raise DataValidationError("Check-in must be a date.")
        if not isinstance(check_out, date) or isinstance(check_out, datetime):
            raise DataValidationError("Check-out must be a date.")
        if check_out <= check_in:
            raise DataValidationError("Check-out must be after check-in.")
        if not isinstance(status, ReservationStatus):
            raise DataValidationError(
                "Reservation status must be a valid ReservationStatus enum."
            )

        self.guest = guest
        self.room = room
        self.check_in = check_in
        self.check_out = check_out

        self.status = status

        if nightly_rate_snapshot is None:
            self._nightly_rate_snapshot = room.nightly_rate

        else:
            if not isinstance(nightly_rate_snapshot, Decimal):
                raise DataValidationError("Nightly rate snapshot must be a Decimal.")
            if not nightly_rate_snapshot.is_finite() or nightly_rate_snapshot <= 0:
                raise DataValidationError(
                    "Nightly rate snapshot must be finite and positive."
                )

            try:
                self._nightly_rate_snapshot = nightly_rate_snapshot.quantize(
                    Decimal("0.01"),
                    rounding=ROUND_HALF_UP,
                )
            except InvalidOperation as exc:
                raise DataValidationError("Nightly rate snapshot is invalid.") from exc

        self._reservation_id: str | None = None
        if reservation_id is not None:
            if not isinstance(reservation_id, str) or not reservation_id.strip():
                raise DataValidationError("Reservation ID must be a valid string.")
            self._reservation_id = reservation_id.strip().upper()

    @property
    def reservation_id(self) -> str | None:
        return self._reservation_id

    @property
    def nightly_rate_snapshot(self) -> Decimal:
        return self._nightly_rate_snapshot

    @property
    def nights(self) -> int:
        return (self.check_out - self.check_in).days

    @property
    def total_cost(self) -> Decimal:
        cost = self._nightly_rate_snapshot * Decimal(self.nights)
        return cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    def to_dict(self) -> dict[str, Any]:
        return {
            "reservation_id": self.reservation_id,
            "guest_id": self.guest.guest_id,
            "room_number": self.room.room_number,
            "check_in": self.check_in.isoformat(),
            "check_out": self.check_out.isoformat(),
            "status": self.status.name,
            "nightly_rate_snapshot": str(self.nightly_rate_snapshot),
        }

    @classmethod
    def from_dict(
        cls,
        data: dict[str, Any],
        guests: dict[str, Guest],
        rooms: dict[int, Room],
    ) -> Reservation:
        try:
            guest_id = data["guest_id"]
            room_number = data["room_number"]
            check_in_data = data["check_in"]
            check_out_data = data["check_out"]
            status_data = data["status"]
            reservation_id = data["reservation_id"]
            rate_data = data["nightly_rate_snapshot"]

        except (KeyError, TypeError) as exc:
            raise DataValidationError("Invalid reservation data.") from exc

        if guest_id not in guests:
            raise DataValidationError(f"Unknown guest '{guest_id}'.")

        if room_number not in rooms:
            raise DataValidationError(f"Unknown room '{room_number}'.")

        if not isinstance(rate_data, str):
            raise DataValidationError("Nightly rate snapshot must be a string.")

        try:
            check_in = date.fromisoformat(check_in_data)
            check_out = date.fromisoformat(check_out_data)
            status = ReservationStatus[status_data]
            nightly_rate_snapshot = Decimal(rate_data)

        except (TypeError, ValueError, KeyError, InvalidOperation) as exc:
            raise DataValidationError("Invalid reservation data.") from exc

        return cls(
            guest=guests[guest_id],
            room=rooms[room_number],
            check_in=check_in,
            check_out=check_out,
            status=status,
            reservation_id=reservation_id,
            nightly_rate_snapshot=nightly_rate_snapshot,
        )


ALLOWED_TRANSITIONS = {
    ReservationStatus.CONFIRMED: {
        ReservationStatus.CHECKED_IN,
        ReservationStatus.CANCELLED,
    },
    ReservationStatus.CHECKED_IN: {
        ReservationStatus.CHECKED_OUT,
    },
    ReservationStatus.CHECKED_OUT: set(),
    ReservationStatus.CANCELLED: set(),
}
