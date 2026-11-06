"""
Render every README figure with Blender, then add labels.

    python readme_assets/scripts/render_all.py            # all scenes
    python readme_assets/scripts/render_all.py sizes      # one scene

Set BLENDER to the Blender executable if it is not on PATH or in the default
Windows install location. Renders run on the CPU in ~1-3 min each.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCENES = ["stack", "flow_paths", "fluid_domain", "sizes", "architectures"]


def find_blender() -> str:
    candidates = [os.environ.get("BLENDER"), shutil.which("blender")]
    base = Path("C:/Program Files/Blender Foundation")
    if base.exists():
        candidates += [str(p / "blender.exe") for p in sorted(base.glob("Blender*"), reverse=True)]
    candidates.append("/Applications/Blender.app/Contents/MacOS/Blender")
    for c in candidates:
        if c and Path(c).exists():
            return c
    sys.exit("Blender not found: set the BLENDER environment variable.")


def main(names):
    blender = find_blender()
    for name in names or SCENES:
        script = HERE / "blender" / f"render_{name}.py"
        print(f"== rendering {name}", flush=True)
        out = subprocess.run([blender, "-b", "--factory-startup", "-P", str(script)],
                             capture_output=True, text=True)
        rendered = [line for line in out.stdout.splitlines() if line.startswith("RENDERED")]
        if out.returncode or not rendered:
            print(out.stdout[-3000:], out.stderr[-3000:])
            sys.exit(f"render_{name}.py failed")
        print(rendered[0][:200], flush=True)
    subprocess.run([sys.executable, str(HERE / "annotate.py")], check=True)


if __name__ == "__main__":
    main(sys.argv[1:])
