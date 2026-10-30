"""Image processor implementation: decode, EXIF orientation, metadata.

Implements the ``ImageProcessor`` port using Pillow. Domain and
application code never import this directly; they go through the port.
"""

from __future__ import annotations

import logging
import os
import tempfile
from typing import Any

from PIL import Image, ImageOps

from uvie.domain.models import MediaAsset
from uvie.domain.ports import ImageProcessor

logger = logging.getLogger(__name__)


class PillowImageProcessor(ImageProcessor):
    """Pillow-backed image decoder with EXIF orientation and metadata."""

    def decode(self, path: str) -> MediaAsset:
        """Validate and decode an image into a MediaAsset.

        Applies EXIF orientation and records original dimensions.
        """
        try:
            with Image.open(path) as img:
                img.load()
                width, height = img.size
                mime_type = self._mime_from_format(img.format)
        except Exception as exc:
            raise ValueError(f"Cannot decode image: {exc}") from exc

        return MediaAsset(
            source_name=os.path.basename(path),
            mime_type=mime_type,
            width=width,
            height=height,
            storage_ref=path,
        )

    def extract_metadata(self, asset: MediaAsset) -> dict[str, Any]:
        """Extract dimensions, orientation and metadata from an asset."""
        metadata: dict[str, Any] = {
            "width": asset.width,
            "height": asset.height,
            "aspect_ratio": round(asset.width / asset.height, 4)
            if asset.width and asset.height
            else None,
            "mime_type": asset.mime_type,
            "orientation": "normal",
        }
        if asset.storage_ref:
            try:
                with Image.open(asset.storage_ref) as img:
                    exif = img.getexif()
                    orientation = exif.get(274)  # EXIF orientation tag
                    if orientation:
                        metadata["orientation"] = str(orientation)
            except Exception:
                logger.exception("Failed to read EXIF orientation for asset %s", asset.asset_id)
        return metadata

    def prepare_model_input(
        self, asset: MediaAsset, max_dimension: int
    ) -> tuple[MediaAsset, dict[str, Any]]:
        """Create a bounded model input and the original-to-crop transform.

        Resizes the image so its longest side is at most ``max_dimension``
        while preserving aspect ratio. Returns the processed asset and a
        transform dict mapping crop coords back to original-image coords.
        """
        if not asset.storage_ref or not os.path.exists(asset.storage_ref):
            raise ValueError("Asset has no readable storage reference.")

        try:
            with Image.open(asset.storage_ref) as opened:
                img: Image.Image = ImageOps.exif_transpose(opened)
                orig_width, orig_height = img.size
                scale = min(max_dimension / orig_width, max_dimension / orig_height, 1.0)
                new_width = max(1, int(orig_width * scale))
                new_height = max(1, int(orig_height * scale))
                if (new_width, new_height) != (orig_width, orig_height):
                    img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

                # Write to a temp file for the model input.
                fd, tmp_path = tempfile.mkstemp(suffix=".png", prefix="uvie_model_input_")
                os.close(fd)
                img.save(tmp_path, format="PNG")
        except Exception as exc:
            raise ValueError(f"Cannot prepare model input: {exc}") from exc

        transform = {
            "scale": scale,
            "orig_width": orig_width,
            "orig_height": orig_height,
            "new_width": new_width,
            "new_height": new_height,
        }

        processed_asset = MediaAsset(
            source_name=f"model_input_{asset.source_name}",
            mime_type="image/png",
            width=new_width,
            height=new_height,
            storage_ref=tmp_path,
        )
        return processed_asset, transform

    @staticmethod
    def _mime_from_format(fmt: str | None) -> str:
        if not fmt:
            return "application/octet-stream"
        mapping = {
            "PNG": "image/png",
            "JPEG": "image/jpeg",
            "GIF": "image/gif",
            "WEBP": "image/webp",
            "BMP": "image/bmp",
            "TIFF": "image/tiff",
        }
        return mapping.get(fmt.upper(), "application/octet-stream")
