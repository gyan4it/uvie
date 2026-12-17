import shutil
from pathlib import Path

import pymupdf
from PIL import Image

try:
    import psutil  # noqa: F401

    print("psutil: available")
except Exception:
    print("psutil: MISSING")

proj = Path(r"C:\Users\Gyan4\Desktop\Rajbardhan XII Pre Board Question 2026-27")
ws = Path(r"C:\UVIE\workspace")
ws.mkdir(parents=True, exist_ok=True)

# 1. Real digital PDF (DOCX export: 23 digital + 2 mixed pages).
shutil.copy2(proj / "work" / "qa" / "SET-1.pdf", ws / "SET1_digital.pdf")

# 2. Real mixed PDF (already staged).
print("SET3 exists:", (ws / "SET3.pdf").exists())

# 3. Scan-equivalent PDF: rasterize a real SET-3 page and embed it, so the
#    page has pixels but no native text (exercises the OCR/scanned branch).
src = pymupdf.open(str(ws / "SET3.pdf"))
pix = src[0].get_pixmap(matrix=pymupdf.Matrix(200 / 72, 200 / 72))
png = ws / "_set3_page1_scan.png"
pix.save(str(png))
w, h = Image.open(png).size
src.close()

out = pymupdf.open()
page = out.new_page(width=w * 72 / 200, height=h * 72 / 200)
page.insert_image(page.rect, filename=str(png))
out.save(str(ws / "SET3_scanned_p1.pdf"))
out.close()

# A second scan page for a 2-page scan-equivalent document.
src = pymupdf.open(str(ws / "SET3.pdf"))
pix = src[1].get_pixmap(matrix=pymupdf.Matrix(200 / 72, 200 / 72))
png2 = ws / "_set3_page2_scan.png"
pix.save(str(png2))
w2, h2 = Image.open(png2).size
src.close()
out = pymupdf.open()
for p, size in ((png, (w, h)), (png2, (w2, h2))):
    page = out.new_page(width=size[0] * 72 / 200, height=size[1] * 72 / 200)
    page.insert_image(page.rect, filename=str(p))
out.save(str(ws / "SET3_scanned_2p.pdf"))
out.close()
png.unlink()
png2.unlink()

print("staged:", sorted(p.name for p in ws.glob("SET*")))
