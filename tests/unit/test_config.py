"""Unit tests for configuration loading."""

from pathlib import Path

import pytest
import yaml

from uvie.application.config_loader import load_config
from uvie.domain.config import UvieConfig


def test_load_defaults() -> None:
    cfg = load_config()
    assert isinstance(cfg, UvieConfig)
    assert cfg.service.host == "127.0.0.1"
    assert cfg.service.port == 8765
    assert cfg.security.allow_remote_urls is False
    assert cfg.models.default_vision_adapter == "ollama"
    assert cfg.models.ollama.model_id == "CONFIGURE_AFTER_BENCHMARK"


def test_load_yaml_file(tmp_path: Path) -> None:
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(
        yaml.safe_dump(
            {
                "service": {"host": "0.0.0.0", "port": 9000, "log_level": "DEBUG"},
                "security": {"allow_remote_urls": True},
            }
        ),
        encoding="utf-8",
    )
    cfg = load_config(cfg_path)
    assert cfg.service.host == "0.0.0.0"
    assert cfg.service.port == 9000
    assert cfg.service.log_level == "DEBUG"
    assert cfg.security.allow_remote_urls is True
    # Unspecified keys keep defaults
    assert cfg.security.max_image_bytes == 20_000_000


def test_env_override_bool_and_int(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("UVIE_SERVICE__PORT", "9999")
    monkeypatch.setenv("UVIE_SERVICE__LOG_LEVEL", "WARNING")
    monkeypatch.setenv("UVIE_SECURITY__ALLOW_REMOTE_URLS", "true")
    monkeypatch.setenv("UVIE_MODELS__OLLAMA__TIMEOUT_SECONDS", "120")
    cfg = load_config()
    assert cfg.service.port == 9999
    assert cfg.service.log_level == "WARNING"
    assert cfg.security.allow_remote_urls is True
    assert cfg.models.ollama.timeout_seconds == 120


def test_missing_file_uses_defaults(tmp_path: Path) -> None:
    cfg = load_config(tmp_path / "does_not_exist.yaml")
    assert cfg.service.host == "127.0.0.1"
