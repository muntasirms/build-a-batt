# README assets

Everything used to produce the figures in the top-level `README.md`. Nothing in here is imported by the `buildabatt` package or the webapp.

```
readme_assets/
├── images/                     final figures referenced by README.md
│   └── raw/                    unlabelled Blender renders + projected anchor points (.png.json)
├── params/                     build parameters for the renders (serpentine battery, 3- and 4-stream FCDI)
├── geometry/                   builds generated from params/, plus fluid domains as STL
└── scripts/
    ├── prepare_geometry.py     builds geometry/ from params/ with the buildabatt library
    ├── render_all.py           runs every Blender scene, then annotate.py
    ├── annotate.py             crops renders and adds labels, leader lines and legends (Pillow)
    ├── capture_webapp_gif.py   drives the webapp with Playwright and records webapp_scale.gif, webapp_hardware.gif and webapp_build.gif
    └── blender/
        ├── scene_kit.py        Blender kit from the schematic-figure skill (illustration-mode renderer)
        ├── common.py           part import / placement, photoreal materials and studio lighting, arrows, serpentine centrelines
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

- Stack order, part orientation and port assignments follow the webapp's 3D viewer (`assemblySequence` in `app/static/js/assembly.js`). The cathode frame is the anode part mirrored in Y, so the two streams use opposite diagonal port pairs.
- The 4-stream figure draws `2 * pairs + 1` membranes per cell, matching the generator's BOM. Membranes are drawn as generic ion-exchange membranes, because AEM vs CEM placement depends on electrode polarity.
- Streamlines in the flow-path and fluid-domain figures follow the serpentine trunk centreline computed from the build parameters (`serpentine_centerlines` mirrors `SerpentineTrunk` in `buildabatt/manifold_patterns.py`).
- The colours on the fluid domain are an illustrative pressure field, not a simulation result, and the image says so. Pressure falls linearly along each serpentine trunk and uniformly across the felt between the two open edge passes.
- The 3- and 4-stream FCDI builds use a 110 mm electrode width so the electrode streams clear the middle chambers' orthogonal ports; the webapp presets match.
