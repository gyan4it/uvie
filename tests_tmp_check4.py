from pathlib import Path
print(Path(r"C:\UVIE\uvie\docs\upgrade\phase-15.1\PHASE_15_1_FINAL_REPORT.md").exists())
print(Path(r"C:\UVIE\uvie\docs\upgrade\phase-15.1\PHASE_15_1_FINAL_REPORT.md").stat().st_size)
