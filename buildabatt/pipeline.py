"""
One-call generation of a complete, manufacturable cell stack.

    import buildabatt

    result = buildabatt.generate("my_cell.json", "out/my_cell")
    for w in result.warnings:
        print(w)

``generate`` writes every part (STEP / STL, plus DXF for sheet-cut parts),
the fluid domains for CFD, ``BOM.txt``, the exact ``build_parameters.json``
used, and ``generation_report.json`` with all generation warnings.
"""
from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from buildabatt._version import __version__
from buildabatt.diagnostics import GenerationWarning, collect_warnings
from buildabatt.generator import FlowCellGenerator
from buildabatt.geometry_exceptions import GeometryStepError
from buildabatt.parameters import CellParameters, ParameterSource, load_parameters

__all__ = [
    "BuildResult",
    "CheckResult",
    "generate",
    "check",
    "bill_of_materials",
    "REPORT_FILENAME",
    "PARAMETERS_FILENAME",
]

REPORT_FILENAME = "generation_report.json"
PARAMETERS_FILENAME = "build_parameters.json"
BOM_FILENAME = "BOM.txt"

PathLike = Union[str, Path]


@dataclass
class CheckResult:
    """Outcome of a fast, CAD-free validation (``check``)."""
    parameters: CellParameters
    warnings: List[GenerationWarning]
    layout: Dict[str, Any] = field(repr=False, default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": "ok",
            "buildabatt_version": __version__,
            "warning_count": len(self.warnings),
            "warnings": [w.to_dict() for w in self.warnings],
        }


@dataclass
class BuildResult:
    """Outcome of a successful ``generate`` run."""
    output_dir: Path
    parameters: CellParameters
    warnings: List[GenerationWarning]
    files: List[Path]
    report_path: Path
    zip_path: Optional[Path] = None
    #: STL filenames written to ``viewer_dir`` (webapp 3D viewer), if requested.
    viewer_files: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": "success",
            "buildabatt_version": __version__,
            "output_dir": str(self.output_dir),
            "report": str(self.report_path),
            "zip": str(self.zip_path) if self.zip_path else None,
            "files": [str(p) for p in self.files],
            "warning_count": len(self.warnings),
            "warnings": [w.to_dict() for w in self.warnings],
        }


def _report(status: str, warnings: List[GenerationWarning], error: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return {
        "status": status,
        "buildabatt_version": __version__,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "warning_count": len(warnings),
        "warnings": [w.to_dict() for w in warnings],
        "error": error,
    }


def _write_json(path: Path, data: Any) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)


def check(params: ParameterSource) -> CheckResult:
    """Validate a design in well under a second, without running the CAD kernel.

    Catches parameter-level problems (unknown keys, port/bolt clashes, impossible
    manifold layouts) and returns every warning. CAD-kernel failures such as an
    oversized fillet only surface during ``generate``.

    Raises ``GeometryStepError`` (with ``.warnings`` attached) if the design is invalid.
    """
    with collect_warnings() as collector:
        try:
            p = load_parameters(params)
            p.warn_unknown_keys()
            gen = FlowCellGenerator(**p.to_dict())
            layout = gen.get_wireframe_layout()
        except GeometryStepError as e:
            e.warnings = collector.warnings
            raise
    return CheckResult(parameters=p, warnings=collector.warnings, layout=layout)


def generate(
    params: ParameterSource,
    output_dir: PathLike,
    *,
    zip_path: Optional[PathLike] = None,
    viewer_dir: Optional[PathLike] = None,
) -> BuildResult:
    """Generate and export every part of the stack described by ``params``.

    Args:
        params: ``CellParameters``, a dict, a JSON string, or a path to a JSON file.
        output_dir: Directory for the design files (created if needed).
        zip_path: Optionally also archive ``output_dir`` to this ``.zip`` path.
        viewer_dir: Webapp use: also write flat preview STLs here.

    Returns a ``BuildResult``. On failure raises ``GeometryStepError`` with
    ``.warnings`` attached, after writing a ``generation_report.json`` with
    ``status: "failed"`` to ``output_dir``.
    """
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    report_path = out / REPORT_FILENAME
    files: List[Path] = []

    with collect_warnings() as collector:
        try:
            p = load_parameters(params)
            p.warn_unknown_keys()
            viewer_files = _export_all(p, out, Path(viewer_dir) if viewer_dir else None, files)
        except GeometryStepError as e:
            e.warnings = collector.warnings
            _write_json(report_path, _report("failed", e.warnings, e.to_dict()))
            raise
        except Exception as e:
            _write_json(report_path, _report("failed", collector.warnings,
                                             {"raw_exception": f"{type(e).__name__}: {e}"}))
            raise

    warnings = collector.warnings
    _write_json(report_path, _report("success", warnings))
    files.append(report_path)

    zip_out = None
    if zip_path is not None:
        zip_base = Path(zip_path)
        if zip_base.suffix.lower() == ".zip":
            zip_base = zip_base.with_suffix("")
        zip_base.parent.mkdir(parents=True, exist_ok=True)
        zip_out = Path(shutil.make_archive(str(zip_base), "zip", out.parent, out.name))

    return BuildResult(
        output_dir=out,
        parameters=p,
        warnings=warnings,
        files=files,
        report_path=report_path,
        zip_path=zip_out,
        viewer_files=viewer_files,
    )


def _export_all(params: CellParameters, out: Path, viewer: Optional[Path], files: List[Path]) -> List[str]:
    from build123d import ExportDXF, export_step, export_stl

    def stl(shape, path: Path):
        export_stl(shape, str(path))
        files.append(path)

    def step(shape, path: Path):
        export_step(shape, str(path))
        files.append(path)

    def dxf(sketch, path: Path):
        exporter = ExportDXF()
        exporter.add_shape(sketch)
        exporter.write(str(path))
        files.append(path)

    def part_dir(name: str) -> Path:
        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        return d

    viewer_files: List[str] = []

    def preview(shape, name: str, listed: bool = True):
        if viewer is None:
            return
        viewer.mkdir(parents=True, exist_ok=True)
        export_stl(shape, str(viewer / name))
        if listed:
            viewer_files.append(name)

    gen = FlowCellGenerator(**params.to_dict())
    arch = params.cell_architecture

    flow_frame = gen.generate_flow_frame()
    flow_field = gen.generate_flow_field()

    end_plate_flat = gen.generate_end_plate(thickness=params.endplate_z)
    end_plate_barbed = (gen.generate_end_plate_with_barbs(thickness=params.endplate_z)
                        if params.use_hose_barbs else None)
    if viewer is not None:
        viewer.mkdir(parents=True, exist_ok=True)
        export_step(end_plate_flat, str(viewer / "end_plate_flat.step"))
        preview(end_plate_flat, "end_plate_flat.stl", listed=False)
        if end_plate_barbed is not None:
            export_step(end_plate_barbed, str(viewer / "end_plate_barbed.step"))
            preview(end_plate_barbed, "end_plate_barbed.stl", listed=False)
    preview(end_plate_barbed if end_plate_barbed is not None else end_plate_flat, "end_plate.stl")

    sheet_parts = [
        ("gasket", gen.generate_gasket(), gen.generate_gasket_part()),
        ("endplate_cc", gen.generate_current_collector(), gen.generate_current_collector_part()),
        ("bipolar_cc", gen.generate_bipolar_current_collector(), gen.generate_bipolar_current_collector_part()),
        ("separator", gen.generate_separator(), gen.generate_separator_part()),
        ("grommet", gen.generate_grommet(), gen.generate_grommet_part()),
    ]
    by_name = {name: part_3d for name, _, part_3d in sheet_parts}
    preview(by_name["endplate_cc"], "endplate_cc.stl")
    preview(by_name["gasket"], "gasket.stl")
    preview(flow_frame, "flow_frame.stl")
    preview(by_name["bipolar_cc"], "bipolar_cc.stl")
    preview(by_name["separator"], "separator.stl")
    preview(by_name["grommet"], "grommet.stl")

    for name, part_2d, part_3d in sheet_parts:
        d = part_dir(name)
        stl(part_3d, d / f"{name}.stl")
        step(part_3d, d / f"{name}.step")
        dxf(part_2d, d / f"{name}.dxf")

    d = part_dir("flow_frame")
    stl(flow_frame, d / "flow_frame.stl")
    step(flow_frame, d / "flow_frame.step")

    fluid_dir = part_dir("flow_field_fluid_domain")
    step(flow_field, fluid_dir / "flow_field_fluid_domain.step")

    if arch in ("fcdi_3", "fcdi_4"):
        chambers = ["middle"] + (["diluate"] if arch == "fcdi_4" else [])
        for chamber in chambers:
            frame = gen.generate_middle_flow_frame(chamber_type=chamber)
            preview(frame, f"flow_frame_{chamber}.stl")
            d = part_dir(f"flow_frame_{chamber}")
            stl(frame, d / f"flow_frame_{chamber}.stl")
            step(frame, d / f"flow_frame_{chamber}.step")
            step(gen.generate_middle_flow_field(chamber_type=chamber),
                 fluid_dir / f"{chamber}_flow_field_fluid_domain.step")

    d = part_dir("end_plate")
    stl(end_plate_flat, d / "end_plate_flat.stl")
    step(end_plate_flat, d / "end_plate_flat.step")
    if end_plate_barbed is not None:
        stl(end_plate_barbed, d / "end_plate_barbed.stl")
        step(end_plate_barbed, d / "end_plate_barbed.step")
    dxf(gen.generate_end_plate_sketch(), d / "end_plate.dxf")

    params_path = out / PARAMETERS_FILENAME
    _write_json(params_path, params.to_dict())
    files.append(params_path)

    bom_path = out / BOM_FILENAME
    with open(bom_path, "w", encoding="utf-8") as f:
        f.write(bill_of_materials(params))
    files.append(bom_path)

    return viewer_files


def bill_of_materials(params: CellParameters) -> str:
    n = params.num_cells
    if params.cell_architecture == "fcdi_3":
        return f"""Bill of Materials for {n} Cell FCDI (3-Stream) Stack:
- Current Collectors: 2
- Endplates: 2
- Flow Frames (Electrode / Slurry): {2 * n}
- Flow Frames (Middle / Desalination): {1 * n}
- Total Flow Frames: {3 * n}
- Separators (AEM): {n}
- Separators (CEM): {n}
- Total Separators: {2 * n}
- Gaskets: {7 * n + 1}
- Graphite Felt: {2 * n}
- Grommets: {8 * (n + 1)}
"""
    if params.cell_architecture == "fcdi_4":
        pairs = params.middle_chamber_pairs
        seps = (2 * pairs + 1) * n
        gaskets = (4 + 2 * (2 * pairs + 1)) * n + 1
        return f"""Bill of Materials for {n} Cell FCDI (4-Stream) Stack ({pairs} middle chamber pair(s) per cell):
- Current Collectors: 2
- Endplates: 2
- Flow Frames (Electrode / Slurry): {2 * n}
- Flow Frames (Concentrate): {pairs * n}
- Flow Frames (Diluate): {pairs * n}
- Total Flow Frames: {(2 + 2 * pairs) * n}
- Separators (Ion Exchange Membranes): {seps}
- Gaskets: {gaskets}
- Graphite Felt: {2 * n}
- Grommets: {8 * (n + 1)}
"""
    return f"""Bill of Materials for {n} Cell Stack:
- Current Collectors: 2
- Endplates: 2
- Gaskets: {5 * n + 1}
- Flow Frames: {2 * n}
- Separators: {n}
- Graphite Felt: {2 * n}
"""
