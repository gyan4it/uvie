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
    for key, value in os.environ.items():
        if not key.startswith("UVIE_"):
            continue
        sections = key[len("UVIE_") :].lower().split("__")
        if len(sections) < 2:
            continue
        target = data
        for section in sections[:-1]:
            target = target.setdefault(section, {})
        target[sections[-1]] = _coerce(value)
    return data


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
        return value
