"""
Human-facing metadata for the parameters, plus the bundled presets and design recipes.

The data lives in ``buildabatt/data`` as JSON so the webapp (through ``/api/schema``,
``/api/presets`` and ``/api/recipes``) and the MkDocs parameter reference read the same
text. ``parameter_schema()`` merges that metadata with each field's type and default
from :class:`~buildabatt.parameters.CellParameters`.
"""
from __future__ import annotations

import json
import typing
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List

from buildabatt.parameters import RENAMED_KEYS, CellParameters

__all__ = ["DATA_DIR", "parameter_info", "parameter_schema", "load_presets", "load_recipes"]

DATA_DIR = Path(__file__).parent / "data"

_TYPE_NAMES = {int: "int", float: "float", str: "str", bool: "bool"}


def _read(path: Path) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def parameter_info() -> Dict[str, Any]:
    """The raw ``parameter_info.json``: ``{"groups": [...], "parameters": {key: {...}}}``."""
    return _read(DATA_DIR / "parameter_info.json")


def _type_name(annotation: Any) -> str:
    args = [a for a in typing.get_args(annotation) if a is not type(None)]
    base = args[0] if args else annotation
    return _TYPE_NAMES.get(base, "str")


def parameter_schema() -> Dict[str, Any]:
    """Everything a UI needs to render and validate the parameter form.

    Each parameter carries its ``type`` and ``default`` from ``CellParameters``.
    Optional fields that default to ``None`` (they inherit from another stream)
    use ``ui_default`` as the value shown in the form.
    """
    info = parameter_info()
    fields = CellParameters.model_fields
    params: List[Dict[str, Any]] = []
    for key, meta in info["parameters"].items():
        entry = {"key": key, **meta}
        if key in fields:
            field = fields[key]
            entry["type"] = _type_name(field.annotation)
            entry["default"] = field.default
        else:
            entry["type"] = "bool" if isinstance(meta.get("ui_default"), bool) else "str"
            entry["default"] = None
        if entry["default"] is None and "ui_default" in meta:
            entry["default"] = meta["ui_default"]
        params.append(entry)
    return {"groups": info["groups"], "parameters": params, "renamed": dict(RENAMED_KEYS)}


def load_presets() -> List[Dict[str, Any]]:
    """Bundled example designs, in display order."""
    presets = [_read(p) for p in sorted((DATA_DIR / "presets").glob("*.json"))]
    return sorted(presets, key=lambda p: p.get("order", 99))


def load_recipes() -> Dict[str, Any]:
    """Design recipes: goals mapped to parameter changes, with the reasons and trade-offs."""
    return _read(DATA_DIR / "recipes.json")
