import subprocess, sys
base = r"C:\UVIE\uvie"
subprocess.run([sys.executable, "-m", "uvie.cli", "project", "register", r"C:\UVIE\workspace", "--json"], cwd=base)
subprocess.run([sys.executable, "-m", "uvie.cli", "project", "list", "--json"], cwd=base)
