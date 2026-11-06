"""
The three cell architectures, as exploded cell cores (gaskets, current
collectors and end plates omitted), 200 mm plates:

  battery  anode frame | separator | cathode frame
  fcdi_3   flow-electrode frame | AEM | middle (desalination) frame | CEM | flow-electrode frame
  fcdi_4   flow-electrode frame | IEM | concentrate frame | IEM | diluate frame | IEM | flow-electrode frame
           (AEM vs CEM depends on electrode polarity, so 4-stream membranes are drawn generically)

Membrane counts follow the generator's BOM ((2 * pairs + 1) membranes per
4-stream cell). Electrode streams cross the electrode front-to-back (Y); the
middle chambers' streams cross left-to-right (X) through the orthogonal ports.

    blender -b --factory-startup -P readme_assets/scripts/blender/render_architectures.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: F401,F403

sc = setup(width_px=2400, height_px=1700, samples=32, style="illustration",
           illustrate=dict(fig_width_mm=2400 / 600 * 25.4, outline_pt=0.4, bands=3, shadow="none"))

GAP = 0.78
IEM = "#b9b1d6"  # 4-stream: membrane type depends on polarity, so drawn as generic ion-exchange membranes
SLURRY = "#4a4f57"
FE = "#6f8196"  # flow-electrode stream arrows
frame = lambda **kw: dict(file="flow_frame/flow_frame.stl", color=COLORS["frame"], **kw)
membrane = lambda color: dict(file="separator/separator.stl", color=color)

cores = [
    ("FBRC Large Format", [
        (frame(fill=COLORS["felt"]), ("y+", COLORS["anolyte"])),
        (membrane(COLORS["separator"]), None),
        (frame(fill=COLORS["felt"], mirror_y=True), ("y-", COLORS["catholyte"])),
    ]),
    ("FCDI 3-Stream", [
        (frame(fill=SLURRY), ("y+", FE)),
        (membrane(COLORS["aem"]), None),
        (dict(file="flow_frame_middle/flow_frame_middle.stl", color=COLORS["frame"], fill="#dcefc4", fill_t=1.0), ("x+", COLORS["diluate"])),
        (membrane(COLORS["cem"]), None),
        (frame(fill=SLURRY, mirror_y=True), ("y-", FE)),
    ]),
    ("FCDI 4-Stream", [
        (frame(fill=SLURRY), ("y+", FE)),
        (membrane(IEM), None),
        (dict(file="flow_frame_middle/flow_frame_middle.stl", color=COLORS["frame"], fill="#bfe6e2", fill_t=1.0), ("x+", COLORS["concentrate"])),
        (membrane(IEM), None),
        (dict(file="flow_frame_diluate/flow_frame_diluate.stl", color=COLORS["frame"], fill="#dcefc4", fill_t=1.0), ("x+", COLORS["diluate"])),
        (membrane(IEM), None),
        (frame(fill=SLURRY, mirror_y=True), ("y-", FE)),
    ]),
]

anchors = {}
COL = 2.75
for c, (name, layers) in enumerate(cores):
    P, D = params(name), design(name)
    W, H = P["plate_x"], P["plate_y"]
    ex, ey = P["electrode_x"], P["electrode_y"]
    ax0, ax1, ay0 = (W - ex) / 2, (W + ex) / 2, (H - ey) / 2
    off = ((c - 1) * COL, 0.0)
    levels = exploded(D, P, [l for l, _ in layers], gap=GAP, offset=off)
    for (layer, flow), z0 in zip(layers, levels):
        if not flow:
            continue
        kind, color = flow
        kw = dict(lift=0.035, offset=off, radius=0.02, head_len=0.13, head_r=0.05)
        if kind == "y+":   # front edge of the electrode toward the back (visible front half)
            for fx in (0.3, 0.7):
                inplane_arrow([(ax0 + fx * ex, ay0 + 6), (ax0 + fx * ex, H / 2 + 5)], P, z0, color, **kw)
        elif kind == "y-":
            for fx in (0.3, 0.7):
                inplane_arrow([(ax0 + fx * ex, H / 2 + 5), (ax0 + fx * ex, ay0 + 6)], P, z0, color, **kw)
        else:              # left to right across the front of the chamber
            inplane_arrow([(ax0 + 6, ay0 + 22), (ax1 - 6, ay0 + 22)], P, z0, color, **kw)
    anchors[f"core{c}_base"] = (off[0], -H * S / 2, 0.0)
    anchors[f"core{c}_top"] = (off[0], 0.0, levels[-1])
    for k, z0 in enumerate(levels):
        anchors[f"core{c}_layer{k}"] = to_world(W, H * 0.3, 0, W, H, z0, offset=off)

look(target=(0.0, 0.0, 2.2), elev_deg=44, azim_deg=0, dist=22, lens_mm=50)
soft_lights()
render(sc, "architectures", anchors)
