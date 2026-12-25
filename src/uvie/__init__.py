"""UVIE package root."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("uvie")
except PackageNotFoundError:  # pragma: no cover - fallback for uninstalled source trees
    __version__ = "2.2.2"
