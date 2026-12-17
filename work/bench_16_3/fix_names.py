"""Normalise a stray trailing space in a filename (one-off)."""

from pathlib import Path

folder = Path(__file__).resolve().parent / "validation_results"
for entry in folder.iterdir():
    cleaned = entry.name.replace(" ", "_")
    if cleaned != entry.name:
        target = folder / cleaned
        entry.rename(target)
        print(f"{entry.name!r} -> {target.name!r}")
