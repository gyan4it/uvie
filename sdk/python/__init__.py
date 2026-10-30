"""UVIE Python SDK (thin client facade over HTTP or in-process services)."""

from .client import UvieClient, UvieClientError

__all__ = ["UvieClient", "UvieClientError"]
