import time
from pathlib import Path
from PIL import Image
import psutil

# stage a small image
src = Path(r"C:\UVIE\workspace\phase15.1\page1_small.png")
img = Image.open(r"C:\UVIE\workspace\phase15.1\page1.png")
img.resize((img.width // 4, img.height // 4)).save(src)

from uvie.application.config_loader import load_config
from uvie.adapters.models.ollama_adapter import OllamaAdapter
from uvie.domain.models import MediaAsset
from uvie.media.validator import validate_media_file

config = load_config(r"C:\UVIE\uvie\config.yaml")
adapter = OllamaAdapter(
    base_url=str(config.models.ollama.base_url),
    model_id=str(config.models.ollama.model_id),
    timeout_seconds=int(config.models.ollama.timeout_seconds),
)
asset = MediaAsset(source_name=src.name, mime_type="image/png", storage_ref=str(src))
proc = psutil.Process()
rss_before = proc.memory_info().rss / (1024*1024)
t0 = time.perf_counter()
try:
    obs = adapter.analyze_image(asset, "Describe the header and layout of this page.", {})
    elapsed = (time.perf_counter() - t0) * 1000
    rss_after = proc.memory_info().rss / (1024*1024)
    print("STATUS: success")
    print("MODEL:", config.models.ollama.model_id)
    print("IMAGE:", src, src.stat().st_size, "bytes")
    print("DURATION_MS:", round(elapsed, 2))
    print("RSS_BEFORE_MB:", round(rss_before, 2))
    print("RSS_AFTER_MB:", round(rss_after, 2))
    print("SUMMARY:", obs.summary[:500])
except Exception as e:
    elapsed = (time.perf_counter() - t0) * 1000
    print("STATUS: failed")
    print("ERROR:", repr(e))
    print("DURATION_MS:", round(elapsed, 2))
finally:
    adapter.close()