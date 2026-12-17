import subprocess, sys
base = r"C:\UVIE\uvie"
subprocess.run([sys.executable, "-m", "uvie.cli", "perceive", r"C:\UVIE\workspace\gaptest\img.png", "--json"], cwd=base)
