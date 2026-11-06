"""
Hero render: exploded single cell (FBRC Large Format, 200 mm) with every part,
graphite-felt electrodes in the frame windows, and the two electrolyte streams
drawn along their real port axes.

Stack order and orientation follow the webapp's 3D viewer (getAssemblySequence /
loadAssembly in app/static/index.html): the cathode frame and top current
collector are mirrored in Y, so the anolyte uses ports (i, i) -> (W-i, W-i) and
the catholyte uses (i, W-i) -> (W-i, i), with i = port_inset_ratio * W.

    blender -b --factory-startup -P readme_assets/scripts/blender/render_stack.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: F401,F403
from mathutils import Matrix, Vector

NAME = "FBRC Large Format"
P = params(NAME)
D = design(NAME)
W, H = P["plate_x"], P["plate_y"]
inset = P["port_inset_ratio"]
i0, i1 = W * inset, W * (1 - inset)
GAP = 0.55  # exploded spacing between successive parts (scene units)

sc = setup(width_px=1150, height_px=2000, samples=32, style="illustration",
           illustrate=dict(fig_width_mm=1150 / 600 * 25.4, outline_pt=0.45, bands=3, shadow="none"))

sequence = [  # (label, file, color, mirror_y, felt)
    ("End plate", "end_plate/end_plate_flat.stl", COLORS["end_plate"], False, False),
    ("Current collector + grommets", "endplate_cc/endplate_cc.stl", COLORS["cc"], False, False),
    ("Gasket", "gasket/gasket.stl", COLORS["gasket"], False, False),
    ("Anode flow frame + felt electrode", "flow_frame/flow_frame.stl", COLORS["frame"], False, True),
    ("Gasket", "gasket/gasket.stl", COLORS["gasket"], False, False),
    ("Separator / membrane", "separator/separator.stl", COLORS["separator"], False, False),
    ("Gasket", "gasket/gasket.stl", COLORS["gasket"], False, False),
    ("Cathode flow frame + felt electrode", "flow_frame/flow_frame.stl", COLORS["frame"], True, True),
    ("Gasket", "gasket/gasket.stl", COLORS["gasket"], False, False),
    ("Current collector + grommets", "endplate_cc/endplate_cc.stl", COLORS["cc"], True, False),
    ("End plate", "end_plate/end_plate_flat.stl", COLORS["end_plate"], False, False),
]
ports = [(i0, i0), (i1, i1), (i0, i1), (i1, i0)]
anchors = {}
levels = {}

for k, (label, rel, color, mirror_y, felt) in enumerate(sequence):
    z0 = k * GAP
    levels[k] = z0
    place(D / rel, W, H, z0, color, mirror_y=mirror_y)
    if felt:
        slab(W / 2, H / 2, P["electrode_x"], P["electrode_y"], P["plate_z_flow"], W, H, z0, COLORS["felt"], rough=0.9)
    if "grommets" in label:
        g = import_stl(D / "grommet/grommet.stl")
        g.data.materials.append(mat(COLORS["grommet"]))
        for j, (px, py) in enumerate(ports):
            inst = g if j == 0 else g.copy()
            if j:
                bpy.context.collection.objects.link(inst)
            inst.matrix_world = Matrix.Translation(to_world(px, py, 0, W, H, z0 + 0.16)) @ Matrix.Diagonal((S, S, S, 1))
    # Leader-line anchor: right edge of the part, a third of the way back.
    anchors[f"part{k}"] = to_world(W, H * 0.35, 0, W, H, z0)

top = levels[len(sequence) - 1] + P["endplate_z"] * S
anode_z, cathode_z = levels[3], levels[7]
below, above = -0.75, top + 0.75


def header(px, py, z_from, z_to, color):
    a = to_world(px, py, 0, W, H, z_from)
    b = to_world(px, py, 0, W, H, z_to)
    arrow([a, b], color, radius=0.03, head_len=0.22, head_r=0.085)


# Inlets rise from below the stack to their own frame; outlets leave from the frame up through the top.
header(i0, i0, below, anode_z + 0.02, COLORS["anolyte"])
header(i1, i1, anode_z + 0.02, above, COLORS["anolyte"])
header(i0, i1, below, cathode_z + 0.02, COLORS["catholyte"])
header(i1, i0, cathode_z + 0.02, above, COLORS["catholyte"])
anchors["anolyte_in"] = to_world(i0, i0, 0, W, H, below)
anchors["catholyte_in"] = to_world(i0, i1, 0, W, H, below)
anchors["anolyte_out"] = to_world(i1, i1, 0, W, H, above)
anchors["catholyte_out"] = to_world(i1, i0, 0, W, H, above)

target = (0.0, 0.0, top / 2)
elev, azim, dist = math.radians(24), math.radians(32), 19.0
loc = (target[0] - math.sin(azim) * math.cos(elev) * dist,
       target[1] - math.cos(azim) * math.cos(elev) * dist,
       target[2] + math.sin(elev) * dist)
camera_look(loc=loc, target=target, lens_mm=80)
soft_lights()

render(sc, "stack_exploded", anchors)
