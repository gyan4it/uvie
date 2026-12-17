from pathlib import Path
p = Path(r"C:\UVIE\workspace\gaptest\img.png")
print("exists:", p.exists())
root = Path(r"C:\UVIE\workspace")
print("workspace exists:", root.exists())
if root.exists():
    for f in root.rglob("*.png"):
        print(f)
