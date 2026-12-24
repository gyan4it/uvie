"""API layer: FastAPI routes and application factory."""

from .app import create_app, create_default_app
from .routes import create_router
from .schemas import (
    AnalyzeImageRequest,
    AnalyzeLayoutRequest,
    AnalyzeVideoRequest,
    ExtractColorsRequest,
    PerceiveRequest,
    ReadDocumentRequest,
    VisualQuestionRequest,
)
from .server import serve

__all__ = [
    "create_app",
    "create_default_app",
    "create_router",
    "serve",
    "AnalyzeImageRequest",
    "AnalyzeLayoutRequest",
    "AnalyzeVideoRequest",
    "ExtractColorsRequest",
    "PerceiveRequest",
    "ReadDocumentRequest",
    "VisualQuestionRequest",
]
