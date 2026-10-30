"""Application configuration: YAML-backed, environment-overridable.

Domain configuration schema. The loader lives in
:mod:`uvie.application.config_loader` to keep domain free of file I/O.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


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


class ProcessingConfig(BaseModel):
    max_concurrent_vlm_requests: int = Field(1, gt=0)
    max_video_duration_seconds: int = Field(300, gt=0)
    max_video_frames: int = Field(48, gt=0)
    video_sampling_fps: int = Field(1, gt=0)
    temp_retention_minutes: int = Field(30, gt=0)


class OllamaConfig(BaseModel):
    base_url: str = Field("http://127.0.0.1:11434")
    model_id: str = Field("CONFIGURE_AFTER_BENCHMARK")
    timeout_seconds: int = Field(180, gt=0)


class ModelsConfig(BaseModel):
    default_vision_adapter: str = Field("ollama")
    ollama: OllamaConfig = OllamaConfig()


class UvieConfig(BaseModel):
    service: ServiceConfig = ServiceConfig()
    security: SecurityConfig = SecurityConfig()
    processing: ProcessingConfig = ProcessingConfig()
    models: ModelsConfig = ModelsConfig()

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
