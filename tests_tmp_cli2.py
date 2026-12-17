import subprocess, sys, json, tempfile, os
from pathlib import Path
base = r"C:\UVIE\uvie"
# tile
subprocess.run([sys.executable, "-m", "uvie.cli", "tile", r"C:\UVIE\workspace\gaptest\img.png", "--json"], cwd=base)
# job create + status
r = subprocess.run([sys.executable, "-m", "uvie.cli", "job", "create", "fp-test", "--pages", "3", "--json"], cwd=base, capture_output=True, text=True)
print(r.stdout)
job_id = json.loads(r.stdout)["job_id"]
subprocess.run([sys.executable, "-m", "uvie.cli", "job", "status", job_id, "--json"], cwd=base)
# perceive
subprocess.run([sys.executable, "-m", "uvie.cli", "perceive", r"C:\UVIE\workspace\gaptest\img.png", "--json"], cwd=base)
# audit (use SET-3 pdf and docx)
src = r"C:\Users\Gyan4\Desktop\Rajbardhan XII Pre Board Question 2026-27\QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-3.pdf"
tgt = r"C:\Users\Gyan4\Desktop\Rajbardhan XII Pre Board Question 2026-27\outputs\QP ACCOUNTANCY (055) CLASS 12 COMMON EXAMINATION SET-3.docx"
subprocess.run([sys.executable, "-m", "uvie.cli", "audit", src, tgt, "--json"], cwd=base)