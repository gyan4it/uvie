import platform
import subprocess
import sys

import psutil

sys.path.insert(0, r"C:\UVIE\uvie\src")
from uvie.application.config_loader import load_config

print("python:", platform.python_version())
print("platform:", platform.platform())
print("cpu:", platform.processor())
print("cores_physical:", psutil.cpu_count(logical=False), "logical:", psutil.cpu_count())
vm = psutil.virtual_memory()
print(f"ram_total_gb: {vm.total / 1024**3:.2f}")
print(f"ram_available_gb: {vm.available / 1024**3:.2f}")

cfg = load_config(r"C:\UVIE\uvie\config.yaml")
print("ollama_base:", cfg.models.ollama.base_url)
print("ollama_model:", cfg.models.ollama.model_id)
print("ollama_timeout_s:", cfg.models.ollama.timeout_seconds)
print("vision_default_max_dimension:", cfg.vision.default_max_dimension)
print("allowed_roots:", cfg.security.allowed_input_roots)
print("policy:", getattr(cfg.security, "default_policy", None))

for case in ("digital", "mixed", "scanned", "scanned2p"):
    out = subprocess.run(  # noqa: S603
        [
            r"C:\UVIE\uvie\.venv\Scripts\python.exe",
            "-c",
            f"import json;d=json.load(open(r'C:\\UVIE\\uvie\\work\\bench_16_2\\{case}.json'));"
            f"r=d['result'];print('{case}',d['wall_ms'],d['peak_rss_mb'],"
            f"r['processed_pages'],r['page_count'],r['page_classifications'],"
            f"r['vlm_usage']['pages_with_vlm'],r['vlm_usage']['budget'],"
            f"[p['timing_ms']['page_processing_ms'] for p in r['pages']])",
        ],
        capture_output=True,
        text=True,
    )
    print(out.stdout.strip() or out.stderr.strip())
