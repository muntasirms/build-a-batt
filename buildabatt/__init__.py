"""
Build-a-Batt: parametric CAD generation for flow batteries and flow
electrochemical cells.

Quick start::

    import buildabatt

    params = buildabatt.default_parameters()
    params.update(plate_x=250, plate_y=250, electrode_x=180, electrode_y=180, num_cells=3)

    result = buildabatt.generate(params, "out/250mm_3cell")
    print(f"{len(result.files)} files, {len(result.warnings)} warnings")

See ``buildabatt --help`` for the equivalent command-line interface.
"""
from buildabatt._version import __version__
from buildabatt.diagnostics import GenerationWarning, GeometryWarning, collect_warnings, emit_warning
from buildabatt.generator import FlowCellGenerator
from buildabatt.geometry_exceptions import GeometryStepError
from buildabatt.parameters import CellParameters, default_parameters, load_parameters
from buildabatt.pipeline import BuildResult, CheckResult, bill_of_materials, check, generate

__all__ = [
    "__version__",
    "generate",
    "check",
    "load_parameters",
    "default_parameters",
    "bill_of_materials",
    "CellParameters",
    "BuildResult",
    "CheckResult",
    "FlowCellGenerator",
    "GeometryStepError",
    "GenerationWarning",
    "GeometryWarning",
    "collect_warnings",
    "emit_warning",
]
