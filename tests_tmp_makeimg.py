from pathlib import Path
from PIL import Image
Path(r"C:\UVIE\workspace\gaptest").mkdir(parents=True, exist_ok=True)
Image.new("RGB", (200, 200), color=(100, 150, 200)).save(r"C:\UVIE\workspace\gaptest\img.png")
print("created")
