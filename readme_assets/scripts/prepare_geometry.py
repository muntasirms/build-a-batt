"""
Prepare the geometry the README renders need, using the buildabatt library.

  * Generates a 4-stream FCDI example from the 3-stream example's parameters
    (exampleGeoms has no 4-stream build).
  * Converts the CFD fluid domains (STEP only) to STL so Blender can import them.

Run from the repository root:
    python readme_assets/scripts/prepare_geometry.py
"""
import json
from pathlib import Path

from build123d import export_stl, import_step

import buildabatt

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "exampleGeoms"
OUT = ROOT / "readme_assets" / "geometry"


def design_dir(name: str) -> Path:
    return EXAMPLES / name / "part design files"


def step_to_stl(step_path: Path, stl_path: Path, tolerance: float = 0.05) -> None:
    stl_path.parent.mkdir(parents=True, exist_ok=True)
    export_stl(import_step(str(step_path)), str(stl_path), tolerance=tolerance, angular_tolerance=0.2)
    print("wrote", stl_path.relative_to(ROOT))


def main() -> None:
    # 4-stream FCDI: same plate, electrode and manifold settings as the 3-stream example.
    params = json.loads((design_dir("FCDI 3-Stream") / "build_parameters.json").read_text())
    params.update(cell_architecture="fcdi_4", middle_chamber_pairs=1)
    fcdi4 = OUT / "FCDI 4-Stream"
    result = buildabatt.generate(params, fcdi4)
    print(f"generated {fcdi4.relative_to(ROOT)} ({len(result.files)} files, {len(result.warnings)} warnings)")

    # Fluid domains (wetted volumes exported for COMSOL / CFD) as STL for rendering.
    step_to_stl(design_dir("FBRC Large Format") / "flow_field_fluid_domain" / "flow_field_fluid_domain.step",
                OUT / "fluid_domains" / "fbrc_200mm_electrode_stream.stl")
    for chamber in ("middle", "diluate"):
        step_to_stl(fcdi4 / "flow_field_fluid_domain" / f"{chamber}_flow_field_fluid_domain.step",
                    OUT / "fluid_domains" / f"fcdi4_{chamber}_stream.stl")


if __name__ == "__main__":
    main()
