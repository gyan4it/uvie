"""OCR package public exports."""

from .tesseract_adapter import AdapterUnavailableError, TesseractOCRAdapter

__all__ = ["AdapterUnavailableError", "TesseractOCRAdapter"]
