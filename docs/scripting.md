# Scripting & Command Line

Everything the webapp does is also available from Python or the command line. A build is fully described by one JSON file of parameters: the same `build_parameters.json` that is included in every webapp download. Share that file and anyone can regenerate the identical cell.

## Installation

```bash
git clone <this repository>
cd build-a-batt
pip install -e .            # library + `buildabatt` command
pip install -e ".[web]"     # also the FastAPI webapp
```

## Command line

```bash
# 1. Start from the defaults (or from a build_parameters.json downloaded from the webapp)
buildabatt defaults -o my_cell.json

# 2. Validate in a few seconds: no CAD kernel, reports warnings
buildabatt check my_cell.json

# 3. Generate every part (STEP/STL, DXF for sheet-cut parts, fluid domains, BOM)
buildabatt generate my_cell.json -o builds/my_cell --zip

# Override individual parameters without editing the file
buildabatt generate my_cell.json --set plate_x=250 --set plate_y=250 --set num_cells=4
```

| Flag | Meaning |
|------|---------|
| `-o, --output` | Output directory (default `<params name>_build`) |
| `--zip` | Also write `<output>.zip` |
| `--set KEY=VALUE` | Override a parameter; repeatable. Values are parsed as JSON (`true`, `3.5`, `"tiled"`), and bare words are treated as strings |
| `--strict` | Exit with code `2` if any warning-severity generation warning is raised |
| `--json` | Print a machine-readable summary (files, warnings, errors) to stdout |

Pass `-` instead of a file name to read the parameters from stdin.

Exit codes: `0` success, `1` invalid design or generation failure, `2` warnings under `--strict`.

## Python

```python
import buildabatt

params = buildabatt.default_parameters()          # plain dict, every field
params.update(plate_x=250, plate_y=250, electrode_x=180, electrode_y=180)

result = buildabatt.generate(params, "builds/250mm")
print(len(result.files), "files written")
for w in result.warnings:
    print(w.severity, w.code, w.message)
```

`generate` and `check` accept a dict, a `CellParameters` model, a JSON string, or a path to a JSON file.

### Parameter sweeps

`check()` runs the parameter and layout validation without the CAD kernel, so it's cheap enough to screen many candidates before generating the few you want:

```python
import buildabatt

base = buildabatt.load_parameters("my_cell.json").to_dict()

for rib in [0.8, 1.0, 1.5, 2.0]:
    for rate in [0.0, 0.05, 0.1]:
        candidate = {**base, "rib_thickness": rib, "distribution_growth_rate": rate}
        try:
            report = buildabatt.check(candidate)
        except buildabatt.GeometryStepError as e:
            print(f"rib={rib} rate={rate}: invalid ({e.raw_exception})")
            continue
        if not any(w.severity == "warning" for w in report.warnings):
            buildabatt.generate(candidate, f"sweep/rib{rib}_rate{rate}")
```

## Output folder

```
builds/my_cell/
├── build_parameters.json        exact parameters used: share this to reproduce the cell
├── generation_report.json       status, buildabatt version, warnings (and the error, if it failed)
├── BOM.txt
├── gasket/                      gasket.dxf  .step  .stl
├── endplate_cc/, bipolar_cc/, separator/, grommet/    (same: DXF + STEP + STL)
├── flow_frame/                  flow_frame.step  .stl
├── flow_frame_middle/, flow_frame_diluate/            (FCDI architectures only)
├── end_plate/                   end_plate.dxf, end_plate_flat.*, end_plate_barbed.* (if barbs)
└── flow_field_fluid_domain/     wetted volumes as STEP, for CFD meshing
```

## Generation warnings

Some problems don't stop the geometry from generating but probably aren't what you intended. These are reported as warnings: printed by the CLI, returned on `result.warnings`, and saved in `generation_report.json` next to the design files so they travel with a shared build.

Each warning has a stable `code`, a `severity` (`info` or `warning`), a `category`, the generation `step` it came from, and the relevant `parameters`:

```json
{
    "code": "unknown_parameter",
    "message": "Parameter 'tiled_shap' is not recognised and was ignored. Did you mean 'tiled_shape'?",
    "severity": "warning",
    "category": "parameters",
    "step": "Parameter Validation",
    "parameters": {"parameter": "tiled_shap", "value": "circle", "suggestion": "tiled_shape"}
}
```

Current warnings:

| Code | When |
|------|------|
| `unknown_parameter` | A JSON key isn't a recognised parameter (usually a typo); it is ignored |
| `unknown_cell_architecture` | `cell_architecture` isn't `battery`, `fcdi_3` or `fcdi_4`; built as `battery` |
| `unknown_manifold_type` | Unrecognised `manifold_type`; fell back to `straight` |
| `unknown_trunk_geometry` | Unrecognised `trunk_geometry`; fell back to `trapezoidal` |
| `deprecated_manifold_pattern` | `serpentine` or `hierarchical_branching` finger patterns (legacy configs only) |
| `no_distribution_channels` | No distribution fingers fit across the electrode edge |
| `parameter_not_applied` | `middle_/diluate_trunk_geometry` is set, but middle chambers always use a tapered trunk (`info` if inherited from the electrode settings) |

Errors that stop generation (for example a port too close to a bolt, or an impossible fillet) raise `GeometryStepError`. Its `.warnings` attribute holds any warnings collected before the failure, and a `generation_report.json` with `"status": "failed"` is still written.
