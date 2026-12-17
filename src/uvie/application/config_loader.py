"""Configuration loader: YAML file with environment-variable overrides.

Environment overrides use a double-underscore section separator, e.g.
``UVIE_SERVICE__HOST=127.0.0.1`` sets ``service.host``. Boolean and integer
values are coerced; everything else is kept as a string.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from uvie.domain.config import UvieConfig


def load_config(
    path: str | Path | None = None,
) -> UvieConfig:
    """Load configuration from a YAML file with env overrides.

    Args:
        path: Optional path to a YAML configuration file. When omitted or
            missing, defaults are used.

    Returns:
        A validated :class:`uvie.domain.config.UvieConfig`.
    """
    data: dict[str, Any] = {}
    if path is not None:
        p = Path(path)
        if p.exists():
            with p.open("r", encoding="utf-8") as handle:
                loaded = yaml.safe_load(handle) or {}
            if not isinstance(loaded, dict):
                raise ValueError("Configuration file must contain a mapping at top level.")
            data = loaded

    data = _apply_env_overrides(data)
    return UvieConfig.model_validate(data)


def _apply_env_overrides(data: dict[str, Any]) -> dict[str, Any]:
    # Backward-compatible alias: UVIE_ALLOWED_INPUT_ROOTS (single-underscore,
    # legacy name) is treated as UVIE_SECURITY__ALLOWED_INPUT_ROOTS.
    legacy_roots = os.environ.get("UVIE_ALLOWED_INPUT_ROOTS")
    if legacy_roots is not None:
        security = data.setdefault("security", {})
        if "allowed_input_roots" not in security:
            security["allowed_input_roots"] = parse_roots(legacy_roots)
    for key, value in os.environ.items():
        if not key.startswith("UVIE_"):
            continue
        if key == "UVIE_ALLOWED_INPUT_ROOTS":
            continue  # handled above as an alias
        sections = key[len("UVIE_") :].lower().split("__")
        if len(sections) < 2:
            continue
        target = data
        for section in sections[:-1]:
            target = target.setdefault(section, {})
        target[sections[-1]] = _coerce(value)
    return data


def parse_roots(value: str) -> list[str]:
    """Parse an allowed-roots value from an environment variable.

    Accepts a JSON array (``'["a","b"]'``), a semicolon-separated list, or a
    comma-separated list. A single path is returned as a one-item list.
    This is the single source of truth shared by the config loader, the MCP
    server fallback, and ``uvie doctor`` so they cannot disagree.
    """
    value = value.strip()
    if not value:
        return []
    if value.startswith("["):
        try:
            import json

            parsed = json.loads(value)
            if isinstance(parsed, list):
                return [str(v) for v in parsed if str(v).strip()]
        except (json.JSONDecodeError, ValueError):
            pass
    sep = ";" if ";" in value else ("," if "," in value else None)
    if sep:
        return [v.strip() for v in value.split(sep) if v.strip()]
    return [value]


def _coerce_roots(value: str) -> list[str]:
    """Deprecated internal alias kept for backward compatibility."""
    return parse_roots(value)


def accepted_root_env_names() -> dict[str, str]:
    """Report which allowed-root env variables are set and their parsed value.

    Used by ``uvie doctor`` to show the effective configuration source.
    """
    recognized = ("UVIE_ALLOWED_INPUT_ROOTS", "UVIE_SECURITY__ALLOWED_INPUT_ROOTS")
    detected: dict[str, str] = {}
    for name in recognized:
        raw = os.environ.get(name)
        if raw is not None and raw.strip():
            detected[name] = raw
    return detected


def _coerce(value: str) -> Any:
    lowered = value.lower()
    if lowered in ("true", "false"):
        return lowered == "true"
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        pass
    # Try JSON parsing for lists/dicts (e.g. UVIE_SECURITY__ALLOWED_INPUT_ROOTS='["a","b"]')
    if (value.startswith("[") and value.endswith("]")) or (
        value.startswith("{") and value.endswith("}")
    ):
        import json

        try:
            return json.loads(value)
        except json.JSONDecodeError:
            pass
    return value
