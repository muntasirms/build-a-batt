"""
Prepare the geometry the README renders need, using the buildabatt library.

  * Generates the builds in readme_assets/params/*.json into readme_assets/geometry/:
      Serpentine 200mm  2-stream battery, 200 mm plate, serpentine trunk manifold
      FCDI 3-Stream     3-stream FCDI, 110 x 130 mm electrode (clears the orthogonal ports)
      FCDI 4-Stream     4-stream FCDI, same dimensions
  * Converts the CFD fluid domains (STEP only) to STL so Blender can import them.

Run from the repository root:
    python readme_assets/scripts/prepare_geometry.py
"""
from pathlib import Path

from build123d import export_stl, import_step

import buildabatt

ROOT = Path(__file__).resolve().parents[2]
PARAMS = ROOT / "readme_assets" / "params"
OUT = ROOT / "readme_assets" / "geometry"

BUILDS = {
    "Serpentine 200mm": "battery_serpentine.json",
    "FCDI 3-Stream": "fcdi_3.json",
    "FCDI 4-Stream": "fcdi_4.json",
}


def step_to_stl(step_path: Path, stl_path: Path, tolerance: float = 0.05) -> None:
    stl_path.parent.mkdir(parents=True, exist_ok=True)
    export_stl(import_step(str(step_path)), str(stl_path), tolerance=tolerance, angular_tolerance=0.2)
    print("wrote", stl_path.relative_to(ROOT))


def main() -> None:
    for name, file in BUILDS.items():
        out = OUT / name
        result = buildabatt.generate(PARAMS / file, out)
        print(f"generated {out.relative_to(ROOT)} ({len(result.files)} files, {len(result.warnings)} warnings)")
        for w in result.warnings:
            print("  warning:", w.message)

    # Fluid domains (wetted volumes exported for COMSOL / CFD) as STL for rendering.
    step_to_stl(OUT / "Serpentine 200mm" / "flow_field_fluid_domain" / "flow_field_fluid_domain.step",
                OUT / "fluid_domains" / "serpentine_200mm_electrode_stream.stl")


if __name__ == "__main__":
    main()
