"""
Anode and cathode flow frames (200 mm plate, serpentine trunk manifold) side by
side, with the electrolyte entering through its port, snaking through the
serpentine trunk, crossing the felt electrode and leaving through the outlet
trunk and the diagonally opposite port.

Streamlines follow the trunk centreline computed from the build parameters
(serpentine_centerlines mirrors buildabatt's SerpentineTrunk). The innermost
pass of each trunk runs open along the electrode edge, so the stream enters the
felt along its whole inlet edge and is collected along the whole outlet edge.

The cathode frame is the same part mirrored in Y (as in the webapp viewer), so
its stream uses the other diagonal pair of ports and crosses the electrode in
the opposite direction.

    blender -b --factory-startup -P readme_assets/scripts/blender/render_flow_paths.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: F401,F403

NAME = "Serpentine 200mm"
P = params(NAME)
D = design(NAME)
W, H = P["plate_x"], P["plate_y"]
i0, i1 = W * P["port_inset_ratio"], W * (1 - P["port_inset_ratio"])
ex, ey = P["electrode_x"], P["electrode_y"]
ax0, ax1 = (W - ex) / 2, (W + ex) / 2
ay0, ay1 = (H - ey) / 2, (H + ey) / 2
trunk_in, trunk_out = serpentine_centerlines(P)

sc = photo_setup(2800, 1500, samples=40)

SEP = 1.25
frames = {"anode": (-SEP, False, COLORS["anolyte"]), "cathode": (SEP, True, COLORS["catholyte"])}
anchors = {}
LIFT = 0.012  # streamlines float just above the frame face
to_w = lambda pts, off: [to_world(x, y, 0, W, H, LIFT, offset=off) for x, y in pts]
for name, (ox, mirror_y, color) in frames.items():
    off = (ox, 0.0)
    exploded(D, P, [dict(file="flow_frame/flow_frame.stl", color=COLORS["frame"], mirror_y=mirror_y,
                         fill=COLORS["felt"])], gap=0, offset=off)

    def m(x, y):  # anode-frame mm coordinates -> this frame's coordinates
        return (x, H - y) if mirror_y else (x, y)

    inlet, outlet = m(i0, i0), m(i1, i1)
    # Into the inlet port from above (the stack's inlet header) ...
    arrow([to_world(*inlet, 0, W, H, 0.55, offset=off), to_world(*inlet, 0, W, H, 0.03, offset=off)],
          color, radius=0.022, head_len=0.13, head_r=0.06)
    # ... through the serpentine inlet trunk (head where it reaches the electrode edge) ...
    thin = dict(radius=0.0055, head_len=0.045, head_r=0.017)
    flow_line(to_w([m(x, y) for x, y in trunk_in], off), color, heads=(0.2, 0.5, 0.8), end_head=False, **thin)
    # ... across the felt ...
    for fx in (0.2, 0.4, 0.6, 0.8):
        x = ax0 + fx * ex
        inplane_arrow([m(x, ay0 + 8), m(x, ay1 - 8)], P, 0.0, color, lift=0.03, offset=off,
                      radius=0.013, head_len=0.09, head_r=0.036)
    # ... collected by the outlet trunk ...
    flow_line(to_w([m(x, y) for x, y in trunk_out], off), color, heads=(0.2, 0.5, 0.8), end_head=False, **thin)
    # ... and up out of the outlet port (the outlet header).
    arrow([to_world(*outlet, 0, W, H, 0.03, offset=off), to_world(*outlet, 0, W, H, 0.55, offset=off)],
          color, radius=0.022, head_len=0.13, head_r=0.06)

    anchors[f"{name}_in"] = to_world(*inlet, 0, W, H, 0.6, offset=off)
    anchors[f"{name}_out"] = to_world(*outlet, 0, W, H, 0.6, offset=off)
    anchors[f"{name}_label"] = to_world(W / 2, -8, 0, W, H, 0.0, offset=off)
    anchors[f"{name}_trunk"] = to_world(*m(W / 2, trunk_in[2][1]), 0, W, H, 0.0, offset=off)

look(target=(0.0, 0.12, 0.05), elev_deg=56, azim_deg=0, dist=14, lens_mm=62)
studio_lights(center=(0, 0, 0), radius=4.0)
shadow_floor(z=-0.004)
render(sc, "flow_paths", anchors)
