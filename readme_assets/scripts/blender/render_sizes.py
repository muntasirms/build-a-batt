"""
Three cells from the same parametric design at true relative scale:
MIT Gen2 (80 mm plate), FBRC Large Format (200 mm) and Big Stack (400 mm),
each as a compact exploded single cell.

    blender -b --factory-startup -P readme_assets/scripts/blender/render_sizes.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: F401,F403

sc = setup(width_px=2400, height_px=1150, samples=32, style="illustration",
           illustrate=dict(fig_width_mm=2400 / 600 * 25.4, outline_pt=0.4, bands=3, shadow="none"))

builds = ["MIT Gen2", "FBRC Large Format", "Big Stack"]
anchors = {}
x = 0.0
centres = []
for k, name in enumerate(builds):
    P, D = params(name), design(name)
    W = P["plate_x"]
    if k:
        x += W * S / 2
    centres.append(x)
    top_plate = "end_plate/end_plate_barbed.stl" if P.get("use_hose_barbs") and (D / "end_plate/end_plate_barbed.stl").exists() \
        else "end_plate/end_plate_flat.stl"
    layers = [
        dict(file="end_plate/end_plate_flat.stl", color=COLORS["end_plate"]),
        dict(file="endplate_cc/endplate_cc.stl", color=COLORS["cc"]),
        dict(file="gasket/gasket.stl", color=COLORS["gasket"]),
        dict(file="flow_frame/flow_frame.stl", color=COLORS["frame"], fill=COLORS["felt"]),
        dict(file="separator/separator.stl", color=COLORS["separator"]),
        dict(file="flow_frame/flow_frame.stl", color=COLORS["frame"], mirror_y=True, fill=COLORS["felt"]),
        dict(file="gasket/gasket.stl", color=COLORS["gasket"]),
        dict(file="endplate_cc/endplate_cc.stl", color=COLORS["cc"], mirror_y=True),
        dict(file=top_plate, color=COLORS["end_plate"]),
    ]
    gap = 0.09 * (W / 100) ** 0.6
    levels = exploded(D, P, layers, gap=gap, offset=(x, 0.0))
    top = levels[-1] + P["endplate_z"] * S
    anchors[f"size{k}_base"] = (x, -P["plate_y"] * S / 2, 0.0)
    anchors[f"size{k}_top"] = (x, 0.0, top + (P["barb_total_height"] * S if "barbed" in top_plate else 0))
    x += W * S / 2 + 1.25

span = x - 1.25
look(target=(span / 2, 0.0, 0.7), elev_deg=20, azim_deg=18, dist=26, lens_mm=60)
soft_lights()
render(sc, "sizes", anchors)
