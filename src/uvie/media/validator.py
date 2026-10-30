"""Media validation: content sniffing, extension mismatch, size and pixel limits.

Media is validated by content signature (magic bytes), not extension alone.
Unsupported or malformed inputs are rejected safely without crashing the
service.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from uvie.domain.errors import lookup_error
from uvie.security.path_validator import PathSecurityError, resolve_allowed_path


class MediaValidationError(Exception):
    """Raised when media fails validation."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


# Magic-byte signatures for supported image formats.
IMAGE_SIGNATURES: dict[bytes, tuple[str, ...]] = {
    b"\x89PNG\r\n\x1a\n": ("image/png",),
    b"\xff\xd8\xff": ("image/jpeg",),
    b"GIF87a": ("image/gif",),
    b"GIF89a": ("image/gif",),
    b"RIFF": ("image/webp",),  # WebP starts with RIFF....WEBP
    b"BM": ("image/bmp",),
    b"MM\x00*": ("image/tiff",),
    b"II*\x00": ("image/tiff",),
}

VIDEO_SIGNATURES: dict[bytes, tuple[str, ...]] = {
    b"\x00\x00\x00\x18ftyp": ("video/mp4",),
    b"\x00\x00\x00\x20ftyp": ("video/mp4",),
    b"\x00\x00\x00\x24ftyp": ("video/mp4",),
    b"\x00\x00\x00\x1cftyp": ("video/mp4",),
    b"\x1a\x45\xdf\xa3": ("video/mkv",),
}

# Max bytes to read for signature sniffing.
SNIFF_BYTES = 32


@dataclass(frozen=True)
class MediaValidationResult:
    """Result of validating a media file."""

    path: Path
    mime_type: str
    media_type: str  # "image" | "video" | "document"
    size_bytes: int
    sha256: str | None = None


def sniff_mime_type(path: Path) -> str | None:
    """Detect MIME type from file content signature.

    Reads the first ``SNIFF_BYTES`` of the file and matches against known
    magic-byte signatures. Falls back to :mod:`imghdr` for images.
    """
    try:
        with path.open("rb") as handle:
            header = handle.read(SNIFF_BYTES)
    except OSError:
        return None

    # WebP needs the full RIFF....WEBP check.
    if header[:4] == b"RIFF" and len(header) >= 12 and header[8:12] == b"WEBP":
        return "image/webp"

    for signature, mime_types in IMAGE_SIGNATURES.items():
        if header.startswith(signature):
            return mime_types[0]
    for signature, mime_types in VIDEO_SIGNATURES.items():
        if header.startswith(signature):
            return mime_types[0]

    return None


# Map of file extension to expected MIME type for extension/content
# mismatch rejection. Only extensions with a definite, single MIME type
# are listed; anything not in this map is not rejected on extension alone.
_EXTENSION_TO_MIME: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".bmp": "image/bmp",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".mp4": "video/mp4",
    ".mkv": "video/mkv",
}


def _check_extension_mismatch(path: Path, mime_type: str) -> None:
    """Reject a file whose extension does not match its detected content type.

    Extension alone is never trusted, but an explicit mismatch between the
    extension and the content signature is treated as unsupported media.
    Extensions with no defined mapping are not rejected on this basis.
    """
    expected = _EXTENSION_TO_MIME.get(path.suffix.lower())
    if expected is not None and expected != mime_type:
        raise MediaValidationError(
            lookup_error("MEDIA_UNSUPPORTED").code,
            f"File extension {path.suffix} does not match detected content type {mime_type}.",
        )


def validate_media_file(
    path: str | os.PathLike[str],
    allowed_roots: list[str] | None = None,
    max_image_bytes: int = 20_000_000,
    max_video_bytes: int = 200_000_000,
    max_pixels: int = 40_000_000,
) -> MediaValidationResult:
    """Validate a media file for security and policy compliance.

    Args:
        path: User-supplied media path.
        allowed_roots: Allowed input directory roots (default-deny).
        max_image_bytes: Maximum allowed image file size.
        max_video_bytes: Maximum allowed video file size.
        max_pixels: Maximum allowed decoded pixel count (width * height).

    Returns:
        A :class:`MediaValidationResult` on success.

    Raises:
        MediaValidationError: With a stable error code on any failure.
    """
    resolved = _resolve_and_check_path(path, allowed_roots)

    try:
        stat = resolved.stat()
    except OSError as exc:
        raise MediaValidationError(
            lookup_error("MEDIA_INVALID").code,
            f"Cannot stat media file: {exc}",
        ) from exc

    size_bytes = stat.st_size
    mime_type = sniff_mime_type(resolved)
    if mime_type is None:
        raise MediaValidationError(
            lookup_error("MEDIA_UNSUPPORTED").code,
            "Could not detect a supported media content signature.",
        )

    # Reject extension/content mismatches: validate by content signature,
    # not extension alone. If the file extension implies a different type
    # than the detected content, treat as unsupported.
    _check_extension_mismatch(resolved, mime_type)

    media_type = _classify_media_type(mime_type)

    # Enforce file size limits by media type.
    if media_type == "image" and size_bytes > max_image_bytes:
        raise MediaValidationError(
            lookup_error("MEDIA_TOO_LARGE").code,
            f"Image size {size_bytes} bytes exceeds limit {max_image_bytes}.",
        )
    if media_type == "video" and size_bytes > max_video_bytes:
        raise MediaValidationError(
            lookup_error("MEDIA_TOO_LARGE").code,
            f"Video size {size_bytes} bytes exceeds limit {max_video_bytes}.",
        )

    # Enforce decoded pixel limit for images.
    if media_type == "image":
        try:
            from PIL import Image

            with Image.open(resolved) as img:
                width, height = img.size
        except Exception as exc:
            raise MediaValidationError(
                lookup_error("MEDIA_INVALID").code,
                f"Cannot decode image dimensions: {exc}",
            ) from exc
        pixels = width * height
        if pixels > max_pixels:
            raise MediaValidationError(
                lookup_error("MEDIA_LIMIT_EXCEEDED").code,
                f"Image pixel count {pixels} exceeds limit {max_pixels}.",
            )

    return MediaValidationResult(
        path=resolved,
        mime_type=mime_type,
        media_type=media_type,
        size_bytes=size_bytes,
    )


def _resolve_and_check_path(
    path: str | os.PathLike[str],
    allowed_roots: list[str] | None,
) -> Path:
    try:
        return resolve_allowed_path(path, allowed_roots)
    except PathSecurityError as exc:
        raise MediaValidationError(exc.code, exc.message) from exc


def _classify_media_type(mime_type: str) -> str:
    if mime_type.startswith("image/"):
        return "image"
    if mime_type.startswith("video/"):
        return "video"
    if mime_type in ("application/pdf",):
        return "document"
    return "document"
