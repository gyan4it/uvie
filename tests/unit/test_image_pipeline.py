"""Image pipeline tests: EXIF orientation, metadata, temp storage cleanup."""

from pathlib import Path

from PIL import Image

from uvie.media.image_processor import PillowImageProcessor
from uvie.storage.temp_store import MediaStorage, TempStore


def test_image_processor_decode(tmp_path: Path) -> None:
    path = tmp_path / "image.png"
    Image.new("RGB", (200, 100), color="blue").save(path, format="PNG")

    processor = PillowImageProcessor()
    asset = processor.decode(str(path))
    assert asset.width == 200
    assert asset.height == 100
    assert asset.mime_type == "image/png"
    assert asset.source_name == "image.png"


def test_image_processor_metadata(tmp_path: Path) -> None:
    path = tmp_path / "image.png"
    Image.new("RGB", (200, 100), color="blue").save(path, format="PNG")

    processor = PillowImageProcessor()
    asset = processor.decode(str(path))
    metadata = processor.extract_metadata(asset)
    assert metadata["width"] == 200
    assert metadata["height"] == 100
    assert metadata["aspect_ratio"] == 2.0
    assert metadata["mime_type"] == "image/png"


def test_prepare_model_input_bounded(tmp_path: Path) -> None:
    path = tmp_path / "large.png"
    Image.new("RGB", (2000, 1000), color="green").save(path, format="PNG")

    processor = PillowImageProcessor()
    asset = processor.decode(str(path))
    processed, transform = processor.prepare_model_input(asset, max_dimension=512)

    assert processed.width <= 512
    assert processed.height <= 512
    assert transform["orig_width"] == 2000
    assert transform["orig_height"] == 1000
    # Scale should shrink to fit 512 on longest side.
    assert abs(transform["scale"] - 512 / 2000) < 1e-6


def test_prepare_model_input_no_upscale(tmp_path: Path) -> None:
    path = tmp_path / "small.png"
    Image.new("RGB", (100, 100), color="green").save(path, format="PNG")

    processor = PillowImageProcessor()
    asset = processor.decode(str(path))
    processed, transform = processor.prepare_model_input(asset, max_dimension=512)

    assert processed.width == 100
    assert processed.height == 100
    assert transform["scale"] == 1.0


def test_temp_store_create_and_cleanup(tmp_path: Path) -> None:
    store = TempStore(base_dir=tmp_path / "temp", retention_minutes=30)
    temp_file = store.create_temp_file(suffix=".png")
    temp_file.path.write_bytes(b"data")

    assert temp_file.path.exists()
    assert not temp_file.cleaned

    store.cleanup_file(temp_file)
    assert not temp_file.path.exists()
    assert temp_file.cleaned


def test_temp_store_cleanup_expired(tmp_path: Path) -> None:
    store = TempStore(base_dir=tmp_path / "temp", retention_minutes=0)
    temp_file = store.create_temp_file(suffix=".png")
    temp_file.path.write_bytes(b"data")

    removed = store.cleanup_expired()
    assert removed == 1
    assert not temp_file.path.exists()


def test_temp_store_cleanup_all(tmp_path: Path) -> None:
    store = TempStore(base_dir=tmp_path / "temp", retention_minutes=30)
    f1 = store.create_temp_file(suffix=".a")
    f2 = store.create_temp_file(suffix=".b")

    removed = store.cleanup_all()
    assert removed == 2
    assert not f1.path.exists()
    assert not f2.path.exists()


def test_media_storage_register_and_get(tmp_path: Path) -> None:
    store = TempStore(base_dir=tmp_path / "temp", retention_minutes=30)
    storage = MediaStorage(temp_store=store)

    storage.register_asset("asset-1", {"width": 100, "height": 100})
    meta = storage.get_asset("asset-1")
    assert meta == {"width": 100, "height": 100}
    assert storage.get_asset("missing") is None
