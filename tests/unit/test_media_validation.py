"""Media validation tests: content sniffing, extension mismatch, limits."""

from pathlib import Path

import pytest
from PIL import Image

from uvie.media.validator import (
    MediaValidationError,
    sniff_mime_type,
    validate_media_file,
)
from uvie.security.path_validator import resolve_allowed_path


def _write_bytes(path: Path, data: bytes) -> None:
    path.write_bytes(data)


def test_sniff_png_signature(tmp_path: Path) -> None:
    path = tmp_path / "image.png"
    _write_bytes(path, b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)
    assert sniff_mime_type(path) == "image/png"


def test_sniff_jpeg_signature(tmp_path: Path) -> None:
    path = tmp_path / "image.jpg"
    _write_bytes(path, b"\xff\xd8\xff" + b"\x00" * 100)
    assert sniff_mime_type(path) == "image/jpeg"


def test_sniff_gif_signature(tmp_path: Path) -> None:
    path = tmp_path / "image.gif"
    _write_bytes(path, b"GIF89a" + b"\x00" * 100)
    assert sniff_mime_type(path) == "image/gif"


def test_sniff_webp_signature(tmp_path: Path) -> None:
    path = tmp_path / "image.webp"
    _write_bytes(path, b"RIFF" + b"\x00" * 4 + b"WEBP" + b"\x00" * 100)
    assert sniff_mime_type(path) == "image/webp"


def test_sniff_unknown_rejects(tmp_path: Path) -> None:
    path = tmp_path / "image.unknown"
    _write_bytes(path, b"\x00\x01\x02\x03" + b"\x00" * 100)
    assert sniff_mime_type(path) is None


def test_extension_mismatch_rejected(tmp_path: Path) -> None:
    # A .png extension but JPEG content signature.
    path = tmp_path / "image.png"
    _write_bytes(path, b"\xff\xd8\xff" + b"\x00" * 100)

    resolved = resolve_allowed_path(str(path), [str(tmp_path)])
    with pytest.raises(MediaValidationError) as exc_info:
        validate_media_file(resolved, [str(tmp_path)])
    assert exc_info.value.code == "MEDIA_UNSUPPORTED"


def test_validate_valid_png(tmp_path: Path) -> None:
    path = tmp_path / "image.png"
    img = Image.new("RGB", (100, 100), color="red")
    img.save(path, format="PNG")

    resolved = resolve_allowed_path(str(path), [str(tmp_path)])
    result = validate_media_file(resolved, [str(tmp_path)])
    assert result.media_type == "image"
    assert result.mime_type == "image/png"
    assert result.size_bytes > 0


def test_validate_too_large_image_rejected(tmp_path: Path) -> None:
    path = tmp_path / "image.png"
    img = Image.new("RGB", (100, 100), color="red")
    img.save(path, format="PNG")

    resolved = resolve_allowed_path(str(path), [str(tmp_path)])
    with pytest.raises(MediaValidationError) as exc_info:
        validate_media_file(resolved, [str(tmp_path)], max_image_bytes=10)
    assert exc_info.value.code == "MEDIA_TOO_LARGE"


def test_validate_pixel_limit_rejected(tmp_path: Path) -> None:
    path = tmp_path / "image.png"
    img = Image.new("RGB", (10000, 10000), color="red")
    img.save(path, format="PNG")

    resolved = resolve_allowed_path(str(path), [str(tmp_path)])
    with pytest.raises(MediaValidationError) as exc_info:
        validate_media_file(resolved, [str(tmp_path)], max_pixels=100)
    assert exc_info.value.code == "MEDIA_LIMIT_EXCEEDED"


def test_validate_path_outside_root_rejected(tmp_path: Path) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    outside = tmp_path / "outside.png"
    _write_bytes(outside, b"\x89PNG\r\n\x1a\n" + b"\x00" * 100)

    with pytest.raises(MediaValidationError) as exc_info:
        validate_media_file(str(outside), [str(allowed)])
    assert exc_info.value.code == "PATH_NOT_ALLOWED"


def test_validate_nonexistent_file_rejected(tmp_path: Path) -> None:
    missing = tmp_path / "does_not_exist.png"
    with pytest.raises(MediaValidationError) as exc_info:
        validate_media_file(str(missing), [str(tmp_path)])
    assert exc_info.value.code == "MEDIA_INVALID"
