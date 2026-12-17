import subprocess, sys
base = r"C:\UVIE\uvie"
subprocess.run([sys.executable, "-m", "uvie.cli", "analyze", r"C:\UVIE\uvie\tmp_test.png", "--json"], cwd=base)
subprocess.run([sys.executable, "-m", "uvie.cli", "compare", r"C:\UVIE\uvie\tmp_test.png", r"C:\UVIE\uvie\tmp_test.png", "--json"], cwd=base)
