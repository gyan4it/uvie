"""Application configuration: YAML-backed, environment-overridable.

Domain configuration schema. The loader lives in
:mod:`uvie.application.config_loader` to keep domain free of file I/O.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class ServiceConfig(BaseModel):
    host: str = Field("127.0.0.1", description="Bind host (loopback by default).")
    port: int = Field(8765, ge=1, le=65535)
    log_level: str = Field("INFO")


class SecurityConfig(BaseModel):
    allowed_input_roots: list[str] = Field(
        default_factory=list, description="Allowed local input directory roots."
    )
    allow_remote_urls: bool = Field(False)
    max_image_bytes: int = Field(20_000_000, gt=0)
    max_video_bytes: int = Field(200_000_000, gt=0)
    max_pixels: int = Field(40_000_000, gt=0)
    # Phase 1 additions
    dynamic_project_access: bool = Field(False)
    staging_enabled: bool = Field(True)
    staging_root: str = Field("C:/UVIE/workspace/.staging")
    staging_cleanup: bool = Field(True)
    max_file_size_mb: int = Field(500, gt=0)


class ProcessingConfig(BaseModel):
    max_concurrent_vlm_requests: int = Field(1, gt=0)
    max_video_duration_seconds: int = Field(300, gt=0)
    max_video_frames: int = Field(48, gt=0)
    video_sampling_fps: int = Field(1, gt=0)
    temp_retention_minutes: int = Field(30, gt=0)
    # Phase 1 additions
    max_cv_workers: int = Field(2, gt=0)
    max_ocr_workers: int = Field(1, gt=0)
    max_vlm_workers: int = Field(1, gt=0)
    queue_enabled: bool = Field(True)
    resumable: bool = Field(True)
    cache_enabled: bool = Field(True)
    cache_dir: str = Field(
        "",
        description="Directory for VLM result cache; empty uses ~/.uvie/vlm_cache.",
    )


class OllamaConfig(BaseModel):
    base_url: str = Field("http://127.0.0.1:11434")
    model_id: str = Field("CONFIGURE_AFTER_BENCHMARK")
    text_model_id: str = Field("CONFIGURE_AFTER_BENCHMARK")
    timeout_seconds: int = Field(180, gt=0)
    connection_timeout_seconds: int = Field(10, ge=1)
    retries: int = Field(1, ge=0)
    vision_capability: str = Field("unknown")
    request_options: dict[str, Any] = Field(default_factory=dict)

    @field_validator("base_url")
    @classmethod
    def _validate_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        if not value.startswith(("http://", "https://")):
            raise ValueError("Ollama base URL must use http:// or https://.")
        return value

    @field_validator("vision_capability")
    @classmethod
    def _validate_vision_capability(cls, value: str) -> str:
        value = value.strip().lower()
        if value not in ("unknown", "supported", "unsupported"):
            raise ValueError("vision_capability must be unknown, supported, or unsupported.")
        return value


class ModelsConfig(BaseModel):
    default_vision_adapter: str = Field("ollama")
    ollama: OllamaConfig = OllamaConfig()


class VisionConfig(BaseModel):
    default_max_dimension: int = Field(1024, gt=0)
    global_analysis_dimension: int = Field(512, gt=0)
    tile_size: int = Field(768, gt=0)
    tile_overlap: int = Field(96, ge=0)
    max_tiles_per_page: int = Field(8, gt=0)


class OcrConfig(BaseModel):
    enabled: bool = Field(False)
    provider: str = Field("tesseract")


class PdfConfig(BaseModel):
    enabled: bool = Field(False)
    raster_dpi: int = Field(150, gt=0)


class UvieConfig(BaseModel):
    service: ServiceConfig = ServiceConfig()
    security: SecurityConfig = SecurityConfig()
    processing: ProcessingConfig = ProcessingConfig()
    models: ModelsConfig = ModelsConfig()
    vision: VisionConfig = VisionConfig()
    ocr: OcrConfig = OcrConfig()
    pdf: PdfConfig = PdfConfig()

    model_config = {
        "json_schema_extra": {
            "example": {
                "service": {"host": "127.0.0.1", "port": 8765, "log_level": "INFO"},
                "security": {
                    "allowed_input_roots": ["C:/UVIE/workspace"],
                    "allow_remote_urls": False,
                },
                "models": {
                    "default_vision_adapter": "ollama",
                    "ollama": {
                        "base_url": "http://127.0.0.1:11434",
                        "model_id": "CONFIGURE_AFTER_BENCHMARK",
                    },
                },
            }
        }
    }
