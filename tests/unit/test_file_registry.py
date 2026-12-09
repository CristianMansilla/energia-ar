"""Unit tests for source file identification."""

from pathlib import Path

import pytest

from energia_ar.ingestion.file_registry import calculate_sha256

pytestmark = pytest.mark.unit


def test_calculate_sha256_known_content(tmp_path: Path) -> None:
    """Verify the checksum of known file content."""
    file_path = tmp_path / "sample.txt"
    file_path.write_bytes(b"abc")

    expected_hash = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"

    assert calculate_sha256(file_path) == expected_hash


def test_calculate_sha256_empty_file(tmp_path: Path) -> None:
    """Verify the checksum of an empty file."""
    file_path = tmp_path / "empty.txt"
    file_path.write_bytes(b"")

    expected_hash = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

    assert calculate_sha256(file_path) == expected_hash


def test_same_content_produces_same_hash(tmp_path: Path) -> None:
    """Verify that identical content produces identical checksums."""
    first_file = tmp_path / "first.txt"
    second_file = tmp_path / "second.txt"

    first_file.write_bytes(b"CAMMESA data")
    second_file.write_bytes(b"CAMMESA data")

    assert calculate_sha256(first_file) == calculate_sha256(second_file)


def test_different_content_produces_different_hash(tmp_path: Path) -> None:
    """Verify that changed content produces a different checksum."""
    file_path = tmp_path / "dataset.txt"

    file_path.write_bytes(b"Version 1")
    original_hash = calculate_sha256(file_path)

    file_path.write_bytes(b"Version 2")
    updated_hash = calculate_sha256(file_path)

    assert original_hash != updated_hash


def test_calculate_sha256_missing_file(tmp_path: Path) -> None:
    """Verify that a missing file raises an appropriate exception."""
    file_path = tmp_path / "missing.txt"

    with pytest.raises(FileNotFoundError):
        calculate_sha256(file_path)
