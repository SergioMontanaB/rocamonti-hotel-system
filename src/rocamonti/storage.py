import json
import os
import tempfile
from pathlib import Path
from typing import Any

import pytest

from .exceptions import HotelError, StorageError
from .hotel import Hotel

CURRENT_VERSION = 1


def save_hotel(hotel: Hotel, path: str | Path) -> None:
    destination = Path(path)
    temp_path: Path | None = None

    try:
        data: dict[str, Any] = {
            "version": CURRENT_VERSION,
            **hotel.to_dict(),
        }

        file_descriptor, temp_name = tempfile.mkstemp(
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
        )
        temp_path = Path(temp_name)

        with os.fdopen(file_descriptor, "w", encoding="utf-8") as file:
            json.dump(data, file, ensure_ascii=False, indent=2)
            file.flush()
            os.fsync(file.fileno())

        os.replace(temp_path, destination)
        temp_path = None

    except Exception as exc:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)

        raise StorageError(f"Could not save hotel data to '{destination}'.") from exc


def load_hotel(path: str | Path) -> Hotel:
    source = Path(path)

    try:
        content = source.read_text(encoding="utf-8")
    except FileNotFoundError:
        return Hotel()
    except OSError as exc:
        raise StorageError(f"Could not read hotel data from '{source}'.") from exc

    if not content.strip():
        raise StorageError("Hotel storage file is empty.")

    try:
        data = json.loads(content)

        if not isinstance(data, dict):
            raise StorageError("Hotel storage must contain a JSON object.")

        version = data.get("version")

        if type(version) is not int or version != CURRENT_VERSION:
            raise StorageError(f"Unsupported or missing storage version: {version!r}.")

        required_keys = {"rooms", "guests", "reservations"}

        if not required_keys.issubset(data):
            raise StorageError("Hotel storage is missing required fields.")

        hotel_data = {key: data[key] for key in required_keys}

        return Hotel.from_dict(hotel_data)

    except StorageError:
        raise
    except (json.JSONDecodeError, HotelError, TypeError, ValueError) as exc:
        raise StorageError("Hotel storage contains invalid data.") from exc


def test_save_hotel_preserves_existing_file_when_replace_fails(
    tmp_path,
    sample_hotel,
    monkeypatch,
):
    file_path = tmp_path / "hotel.json"
    original_content = '{"original": true}'
    file_path.write_text(original_content, encoding="utf-8")

    def fail_replace(source, destination):
        raise OSError("Simulated replacement failure")

    monkeypatch.setattr("rocamonti.storage.os.replace", fail_replace)

    with pytest.raises(StorageError):
        save_hotel(sample_hotel, file_path)

    assert file_path.read_text(encoding="utf-8") == original_content
    assert list(tmp_path.glob("*.tmp")) == []


def test_save_hotel_accepts_string_path(tmp_path, sample_hotel):
    file_path = str(tmp_path / "hotel.json")

    save_hotel(sample_hotel, file_path)

    assert load_hotel(file_path).to_dict() == sample_hotel.to_dict()
