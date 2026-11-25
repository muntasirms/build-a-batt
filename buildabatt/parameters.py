"""
The cell parameter schema shared by the CLI, the Python API and the webapp.

A build is fully described by a flat JSON object of these fields - the same
``build_parameters.json`` the webapp exports - so designs can be shared,
version-controlled and regenerated exactly. Any field left out uses its default.
"""
from __future__ import annotations

import difflib
import json
from os import PathLike
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Union

from pydantic import BaseModel, ConfigDict, PrivateAttr

from buildabatt.diagnostics import emit_warning

__all__ = ["CellParameters", "ParameterSource", "load_parameters", "default_parameters"]

#: Keys the webapp's "Export JSON" button includes that are UI state, not geometry.
UI_ONLY_KEYS = frozenset({"mirror_concentrate_settings"})

#: Former parameter names -> current names. Old JSON files still load; each old
#: key is mapped to its new name and reported with an info-level warning.
RENAMED_KEYS = {
    "plate_z_flow": "electrode_gap",
    "middle_frame_thickness": "middle_gap",
}


class CellParameters(BaseModel):
    # Unknown keys are kept (not rejected) so they can be reported as warnings -
    # a misspelled key in a hand-edited JSON otherwise silently does nothing.
    model_config = ConfigDict(extra="allow")
    _renamed: Dict[str, str] = PrivateAttr(default_factory=dict)

    def __init__(self, **data: Any) -> None:
        renamed = {}
        for old, new in RENAMED_KEYS.items():
            if old in data:
                value = data.pop(old)
                data.setdefault(new, value)  # the new name wins if both are given
                renamed[old] = new
        super().__init__(**data)
        self._renamed = renamed

    num_cells: int = 1
    cell_architecture: str = "battery"  # "battery", "fcdi_3", "fcdi_4"
    # Charge-transport length of the middle (diluate/concentrate) chamber: the
    # membrane-to-membrane distance ions cross, i.e. the middle frame thickness.
    middle_gap: float = 1.0
    middle_chamber_pairs: int = 1

    # Middle (Stream 3 / Concentrate) Manifold Settings
    middle_manifold_max_width: Optional[float] = None
    middle_manifold_min_width: Optional[float] = None
    middle_distribution_length: Optional[float] = None
    middle_distribution_growth_rate: Optional[float] = None
    middle_rib_thickness: Optional[float] = None
    middle_distribution_pattern: Optional[str] = None
    middle_trunk_geometry: Optional[str] = None

    # Diluate (Stream 4 / Diluent) Manifold Settings
    diluate_manifold_max_width: Optional[float] = None
    diluate_manifold_min_width: Optional[float] = None
    diluate_distribution_length: Optional[float] = None
    diluate_distribution_growth_rate: Optional[float] = None
    diluate_rib_thickness: Optional[float] = None
    diluate_distribution_pattern: Optional[str] = None
    diluate_trunk_geometry: Optional[str] = None
    plate_x: float = 200.0
    plate_y: float = 200.0
    # Charge-transport length of each electrode chamber: the current-collector-to-
    # membrane distance, i.e. the flow frame thickness (and compressed electrode thickness).
    electrode_gap: float = 1.0
    electrode_x: float = 130.0
    electrode_y: float = 130.0
    manifold_wall_thickness: float = 0.0
    manifold_max_width: float = 15.0
    manifold_min_width: float = 10.0
    distribution_length: float = 0.0
    distribution_growth_rate: float = 0.05
    rib_thickness: float = 1.0
    distribution_pattern: str = "exp"
    # Manifold pattern type: "straight" (standard) or "tiled" (active).
    # NOTE: "serpentine" and "hierarchical_branching" manifold patterns are DEPRECATED and not in use
    # in the current version of the webapp. Retained for backward compatibility with legacy configs.
    manifold_type: str = "straight"
    # [DEPRECATED] Serpentine manifold pattern parameters (distinct from trunk_geometry serpentine):
    serpentine_amplitude: float = 2.0
    serpentine_bends: int = 4
    # Tiled unit cell manifold pattern parameters:
    tiled_shape: str = "diamond"
    tiled_width: float = 3.0
    tiled_height: float = 3.0
    tiled_overlap: float = 0.5
    # [DEPRECATED] Hierarchical branching manifold pattern parameters:
    branching_factor: int = 2
    max_depth: int = 3
    min_final_gap: float = 2.0
    width_rule: str = "area_preserving"
    branch_angle: float = 30.0
    branch_position_ratio: float = 0.8
    root_mode: str = "segment"
    trunk_geometry: str = "trapezoidal"
    serpentine_trunk_channel_width: float = 3.0
    serpentine_trunk_total_length: float = 300.0
    liquid_port_diameter: float = 10.0
    port_inset_ratio: float = 0.125
    grommet_outer_diameter: float = 18.0
    grommet_fit_tolerance: float = 0.25
    bolts_per_side: int = 3
    bolt_diameter: float = 6.3
    fillet_ratio: float = 0.04
    endplate_x_offset: float = 20.0
    endplate_y_offset: float = 20.0
    gasket_x_offset: float = 0.0
    gasket_y_offset: float = 0.0
    current_collector_x_offset: float = 0.0
    current_collector_y_offset: float = 0.0
    current_collector_tab_length: float = 50.0
    current_collector_tab_width: float = 30.0
    current_collector_tab_hole_radius: float = 4.15

    endplate_z: float = 12.0
    use_hose_barbs: bool = False
    barb_total_height: float = 20.0
    barb_inner_radius: float = 3.0
    barb_stem_radius: float = 4.5
    barb_outer_radius: float = 6.0
    barb_count: int = 3
    barb_base_fillet: float = 3.0

    def to_dict(self) -> Dict[str, Any]:
        """Recognised parameters only (unknown keys dropped) - what gets built and exported."""
        return {name: getattr(self, name) for name in type(self).model_fields}

    def unknown_keys(self) -> List[str]:
        return [k for k in (self.model_extra or {}) if k not in UI_ONLY_KEYS]

    def warn_unknown_keys(self) -> None:
        """Emit an ``unknown_parameter`` warning (with a spelling suggestion) per unrecognised key,
        and a ``renamed_parameter`` info notice per former parameter name that was mapped."""
        for old, new in self._renamed.items():
            emit_warning(
                "renamed_parameter",
                f"Parameter '{old}' has been renamed to '{new}'; the value was applied to '{new}'. "
                f"Update your JSON to use '{new}'.",
                severity="info",
                category="parameters",
                step="Parameter Validation",
                parameter=old,
                renamed_to=new,
            )
        known = list(type(self).model_fields)
        for key in self.unknown_keys():
            suggestion = difflib.get_close_matches(key, known, n=1)
            hint = f" Did you mean '{suggestion[0]}'?" if suggestion else ""
            emit_warning(
                "unknown_parameter",
                f"Parameter '{key}' is not recognised and was ignored.{hint}",
                category="parameters",
                step="Parameter Validation",
                parameter=key,
                value=self.model_extra[key],
                suggestion=suggestion[0] if suggestion else None,
            )


ParameterSource = Union[CellParameters, Mapping[str, Any], str, PathLike]


def load_parameters(source: ParameterSource) -> CellParameters:
    """Build ``CellParameters`` from a model, a dict, a JSON file path, or a JSON string.

    Raises ``pydantic.ValidationError`` for values of the wrong type.
    """
    if isinstance(source, CellParameters):
        return source
    if isinstance(source, Mapping):
        return CellParameters(**source)
    if isinstance(source, (str, PathLike)):
        text = str(source)
        if not isinstance(source, PathLike) and text.lstrip().startswith("{"):
            data = json.loads(text)
        else:
            with open(Path(source), encoding="utf-8") as f:
                data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("Parameter JSON must be an object of {parameter: value} pairs.")
        return CellParameters(**data)
    raise TypeError(f"Cannot load parameters from {type(source).__name__}")


def default_parameters() -> Dict[str, Any]:
    """Every parameter with its default value - a starting point for new builds or sweeps."""
    return CellParameters().to_dict()
