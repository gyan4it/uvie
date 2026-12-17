from pathlib import Path
p = Path(r"C:\UVIE\uvie\config.yaml")
print("exists:", p.exists())
if p.exists():
    print(p.read_text())
