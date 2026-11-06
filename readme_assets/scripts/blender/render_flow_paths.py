"""
Anode and cathode flow frames (FBRC Large Format, 200 mm) side by side, with
the electrolyte entering through its port, crossing the felt electrode and
leaving through the diagonally opposite port.

The cathode frame is the same part mirrored in Y (as in the webapp viewer), so
its stream uses the other diagonal pair of ports and crosses the electrode in
the opposite direction.

    blender -b --factory-startup -P readme_assets/scripts/blender/render_flow_paths.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: F401,F403

NAME = "FBRC Large Format"
P = params(NAME)
D = design(NAME)
W, H = P["plate_x"], P["plate_y"]
i0, i1 = W * P["port_inset_ratio"], W * (1 - P["port_inset_ratio"])
ex, ey = P["electrode_x"], P["electrode_y"]
ax0, ax1 = (W - ex) / 2, (W + ex) / 2
ay0, ay1 = (H - ey) / 2, (H + ey) / 2

sc = setup(width_px=2200, height_px=1150, samples=32, style="illustration",
           illustrate=dict(fig_width_mm=2200 / 600 * 25.4, outline_pt=0.45, bands=3, shadow="none"))

SEP = 1.25
frames = {"anode": (-SEP, False, COLORS["anolyte"]), "cathode": (SEP, True, COLORS["catholyte"])}
anchors = {}
for name, (ox, mirror_y, color) in frames.items():
    off = (ox, 0.0)
    exploded(D, P, [dict(file="flow_frame/flow_frame.stl", color=COLORS["frame"], mirror_y=mirror_y,
                         fill=COLORS["felt"])], gap=0, offset=off)

    def m(x, y):  # anode-frame mm coordinates -> this frame's coordinates
        return (x, H - y) if mirror_y else (x, y)

    inlet, outlet = m(i0, i0), m(i1, i1)
    # Into the inlet port from above (the stack's inlet header) ...
    a = to_world(*inlet, 0, W, H, 0.55, offset=off)
    b = to_world(*inlet, 0, W, H, 0.03, offset=off)
    arrow([a, b], color, radius=0.022, head_len=0.13, head_r=0.06)
    # ... across the electrode ...
    for fx in (0.2, 0.4, 0.6, 0.8):
        x = ax0 + fx * ex
        y_start, y_end = (ay0 + 10, ay1 - 10)
        p0, p1 = m(x, y_start), m(x, y_end)
        inplane_arrow([p0, p1], P, 0.0, color, lift=0.03, offset=off, radius=0.014, head_len=0.1, head_r=0.04)
    # ... and out of the outlet port (the outlet header).
    a = to_world(*outlet, 0, W, H, 0.03, offset=off)
    b = to_world(*outlet, 0, W, H, 0.55, offset=off)
    arrow([a, b], color, radius=0.022, head_len=0.13, head_r=0.06)

    anchors[f"{name}_in"] = to_world(*inlet, 0, W, H, 0.6, offset=off)
    anchors[f"{name}_out"] = to_world(*outlet, 0, W, H, 0.6, offset=off)
    anchors[f"{name}_label"] = to_world(W / 2, -8, 0, W, H, 0.0, offset=off)
    anchors[f"{name}_manifold"] = to_world(W / 2, *([H - ay0 + 6] if mirror_y else [ay0 - 6]), 0, W, H, 0.0, offset=off)

look(target=(0.0, 0.15, 0.1), elev_deg=50, azim_deg=0, dist=14, lens_mm=60)
soft_lights()
render(sc, "flow_paths", anchors)
