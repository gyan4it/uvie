from uvie.application.config_loader import load_config
from uvie.domain.config import UvieConfig


def test_phase1_defaults_present() -> None:
    cfg = load_config()
    assert isinstance(cfg, UvieConfig)
    assert cfg.security.staging_enabled is True
    assert cfg.security.staging_root == "C:/UVIE/workspace/.staging"
    assert cfg.security.dynamic_project_access is False
    assert cfg.processing.max_cv_workers == 2
    assert cfg.processing.max_ocr_workers == 1
    assert cfg.processing.max_vlm_workers == 1
    assert cfg.processing.queue_enabled is True
    assert cfg.processing.resumable is True
    assert cfg.processing.cache_enabled is True
    assert cfg.vision.default_max_dimension == 1024
    assert cfg.ocr.provider == "tesseract"
    assert cfg.pdf.raster_dpi == 150
    assert cfg.models.ollama.retries == 1
