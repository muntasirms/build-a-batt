# README assets

Everything used to produce the figures in the top-level `README.md`. Nothing in here is imported by the `buildabatt` package or the webapp.

```
readme_assets/
├── images/                     final figures referenced by README.md
│   └── raw/                    unlabelled Blender renders + projected anchor points (.png.json)
├── geometry/                   geometry generated for the renders (4-stream FCDI build, fluid domains as STL)
└── scripts/
    ├── prepare_geometry.py     builds geometry/ with the buildabatt library
    ├── render_all.py           runs every Blender scene, then annotate.py
    ├── annotate.py             crops renders and adds labels, leader lines and legends (Pillow)
    ├── capture_webapp_gif.py   drives the webapp with Playwright and records webapp_demo.gif
    └── blender/
        ├── scene_kit.py        Blender kit from the schematic-figure skill (illustration-mode renderer)
        ├── common.py           part import / placement, arrows, palette
        └── render_*.py         one scene per figure
```

## Regenerating

From the repository root, with the package installed (`pip install -e ".[web]"`):

```bash
pip install -r readme_assets/requirements.txt
python readme_assets/scripts/prepare_geometry.py        # ~1 min
python readme_assets/scripts/render_all.py              # Blender 4.x, ~2 min per scene on a CPU
python readme_assets/scripts/capture_webapp_gif.py      # needs Chrome or Edge, and ffmpeg
```

Set `BLENDER` to the Blender executable if it is not on PATH. To relabel without re-rendering, run `annotate.py` on its own.

## Accuracy notes

- Stack order, part orientation and port assignments follow the webapp's 3D viewer (`getAssemblySequence` / `loadAssembly` in `app/static/index.html`). The cathode frame is the anode part mirrored in Y, so the two streams use opposite diagonal port pairs.
- The 4-stream figure draws `2 * pairs + 1` membranes per cell, matching the generator's BOM. Membranes are drawn as generic ion-exchange membranes, because AEM vs CEM placement depends on electrode polarity.
- The colours and streamlines on the fluid domain are illustrative, not a simulation result. The image says so.
