# JSON Storage Specification

This document defines the JSON persistence format and storage rules for Rocamonti Hotel System v1.

Its purpose is to establish a consistent contract for serializing, saving, loading, and validating hotel data before implementing the storage layer.

## 1. JSON structure

The hotel data is stored in a single JSON file.

```json
{
  "version": 1,
  "rooms": [
    {
      "room_number": 101,
      "room_type": "SINGLE",
      "nightly_rate": "150000.00"
    }
  ],
  "guests": [
    {
      "name": "John Doe",
      "email": "john@example.com",
      "phone_number": "1234567890",
      "document_type": "PASSPORT",
      "document_number": "A12345"
    }
  ],
  "reservations": [
    {
      "reservation_id": "R1",
      "guest_id": "PASSPORT-A12345",
      "room_number": 101,
      "check_in": "2026-07-01",
      "check_out": "2026-07-05",
      "status": "CONFIRMED",
      "nightly_rate_snapshot": "150000.00"
    }
  ]
}
```

## 2. Serialization conventions

- Monetary values must be stored as strings with exactly two decimal places.
- Dates must use ISO 8601 format (`YYYY-MM-DD`).
- Enums must be serialized using their `name`, not their `value`.
- Reservations must reference guests using `guest_id`.
- Reservations must reference rooms using `room_number`.
- Reservations must not duplicate complete guest or room information.

## 3. Field definitions

### Version

The `version` field identifies the storage format version.

It allows future changes to the JSON structure while maintaining compatibility with previously saved data.

Version 1 files must contain `"version": 1`. Unsupported versions must raise `StorageError`.

### Nightly rate snapshot

The `nightly_rate_snapshot` field in a reservation represents the room's nightly rate at the moment the reservation was created.

It must be preserved independently of the room's current nightly rate.

This ensures that historical reservation costs remain unchanged if room prices are updated.

### Reservation IDs

Reservation IDs follow the format `R1`, `R2`, `R3`, and so on.

When loading a hotel, the next ID must be calculated using the highest existing numeric ID plus one.

If no reservations exist, the next ID must start at 1.

## 4. File handling and validation

| Situation | Expected behavior |
|---|---|
| File does not exist | Return an empty Hotel instance |
| File exists but is empty | Raise `StorageError` |
| Malformed JSON | Raise `StorageError` |
| Missing required field | Raise `StorageError` |
| Invalid date, enum, or decimal | Raise `StorageError` |
| Reservation references a nonexistent guest | Raise `StorageError` |
| Reservation references a nonexistent room | Raise `StorageError` |
| Duplicate room numbers | Raise `StorageError` |
| Duplicate guest IDs | Raise `StorageError` |
| Duplicate reservation IDs | Raise `StorageError` |

Loading must validate the entire file before returning a usable Hotel instance.

Storage-related errors must be exposed through `StorageError`, preserving the original exception as the cause when appropriate.

## 5. Safe file writing

Saving must use an atomic writing strategy.

1. Serialize the complete hotel data.
2. Write the JSON content to a temporary file in the same directory as the destination file.
3. Flush and close the temporary file.
4. Replace the destination file using an atomic rename operation.

If writing fails before replacement, the original file must remain intact.

Temporary files must be cleaned up when possible.

## 6. Responsibilities

### Models (`models.py`)

- Each model (`Room`, `Guest`, and `Reservation`) is responsible for its own serialization and deserialization through `to_dict()` and `from_dict()`.
- `Reservation` resolves its guest and room references using the dictionaries provided during deserialization.
- Models validate and reconstruct their own data.

### Hotel (`hotel.py`)

- `Hotel.to_dict()` serializes the complete hotel state, including rooms, guests, and reservations.
- `Hotel.from_dict()` reconstructs the hotel aggregate in dependency order:
  1. Rooms
  2. Guests
  3. Reservations
- The hotel ensures reservations reference the same room and guest instances registered in the aggregate.
- The hotel restores the next reservation ID based on the highest existing numeric reservation ID.

### Storage (`storage.py`)

- Handles JSON file reading and writing.
- Converts between JSON data and the hotel aggregate using `Hotel.to_dict()` and `Hotel.from_dict()`.
- Handles missing files, malformed JSON, filesystem errors, and converts relevant failures into `StorageError`.
- Implements atomic writes using a temporary file and replacement.
- Does not contain hotel business logic or model reconstruction logic.

## 7. Reservation reconstruction

Reservations must be reconstructed using references to the existing Guest and Room objects.

The loader must first reconstruct rooms and guests, then reconstruct reservations using those objects.

The saved `nightly_rate_snapshot` must be restored independently of the current room rate.

This preserves object relationships and historical reservation costs after loading.

- `save_hotel()` raises `StorageError` if the destination directory does not exist. It does not create directories automatically.
- `load_hotel()` raises `StorageError` if the file contains invalid UTF-8 data.
- `load_hotel()` raises `StorageError` if the stored data contains overlapping active reservations for the same room.
