"""
The exported fluid domain (flow_field_fluid_domain.step, the wetted volume of
one 200 mm electrode stream with serpentine trunks) coloured with an
ILLUSTRATIVE pressure field, to show the kind of COMSOL / CFD study the export
is meant for. The colours are not a simulation result. They are built to follow
the real flow path:

  * inlet trunk: pressure falls linearly with distance along the serpentine
    centreline (a long, narrow channel at constant flow);
  * electrode: the innermost passes run open along the felt's inlet and outlet
    edges (a Z-type header pair), so the felt sees a nearly uniform front-to-back
    drop between the two edge pressures at each x;
  * outlet trunk: falls along its centreline to zero at the outlet port.

The field is baked into an image texture over the plate (numpy + kd-tree on the
centreline), then mapped through viridis.

    blender -b --factory-startup -P readme_assets/scripts/blender/render_fluid_domain.py
"""
import os
import sys

import numpy as np
from mathutils import kdtree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: F401,F403

NAME = "Serpentine 200mm"
P = params(NAME)
W, H = P["plate_x"], P["plate_y"]
ex, ey = P["electrode_x"], P["electrode_y"]
ax0, ax1 = (W - ex) / 2, (W + ex) / 2
ay0, ay1 = (H - ey) / 2, (H + ey) / 2
i0, i1 = W * P["port_inset_ratio"], W * (1 - P["port_inset_ratio"])
DROP_IN, DROP_OUT = 0.4, 0.4  # share of the total pressure drop in each serpentine trunk (illustrative)


# ── Illustrative pressure field, baked to an image over the plate ─────────────
def resample(pts, step=0.25):
    """Polyline -> dense points with cumulative arc length."""
    out, s = [], []
    acc = 0.0
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        seg = math.hypot(xb - xa, yb - ya)
        n = max(1, int(seg / step))
        for k in range(n):
            t = k / n
            out.append((xa + (xb - xa) * t, ya + (yb - ya) * t))
            s.append(acc + seg * t)
        acc += seg
    out.append(pts[-1])
    s.append(acc)
    return out, np.array(s), acc


def tree(pts):
    kd = kdtree.KDTree(len(pts))
    for k, (x, y) in enumerate(pts):
        kd.insert((x, y, 0.0), k)
    kd.balance()
    return kd


trunk_in, trunk_out = serpentine_centerlines(P)
pin, sin, Lin = resample(trunk_in)
pout, sout, Lout = resample(trunk_out)
kin, kout = tree(pin), tree(pout)


def p_inlet(x, y):
    return 1.0 - DROP_IN * sin[kin.find((x, y, 0.0))[1]] / Lin


def p_outlet(x, y):
    return DROP_OUT * (1.0 - sout[kout.find((x, y, 0.0))[1]] / Lout)


RES = 0.25  # mm per pixel
n = int(round(W / RES))
field = np.zeros((n, n), dtype=np.float32)
xs = (np.arange(n) + 0.5) * RES
edge_in_y, edge_out_y = trunk_in[-1][1], trunk_out[0][1]  # centrelines of the passes open to the felt
p_edge_in = np.array([p_inlet(x, edge_in_y) for x in xs])
p_edge_out = np.array([p_outlet(x, edge_out_y) for x in xs])
for j in range(n):
    y = (j + 0.5) * RES
    if y < ay0:
        field[j] = [p_inlet(x, y) for x in xs]
    elif y > ay1:
        field[j] = [p_outlet(x, y) for x in xs]
    else:  # felt: linear between the two edge pressures at each x
        t = (y - ay0) / ey
        field[j] = p_edge_in + (p_edge_out - p_edge_in) * t

sc = photo_setup(2400, 1500, samples=48)  # before creating the image: setup resets Blender's data
img = bpy.data.images.new("pressure", width=n, height=n, alpha=False, float_buffer=True)
img.colorspace_settings.name = "Non-Color"
rgba = np.repeat(field[:, :, None], 4, axis=2)
rgba[:, :, 3] = 1.0
img.pixels.foreach_set(rgba.ravel())

# ── Scene ─────────────────────────────────────────────────────────────────────

dom = import_stl(GEOMETRY / "fluid_domains" / "serpentine_200mm_electrode_stream.stl")
# Thin sheet (1 mm): exaggerate thickness x4 so the domain reads as a volume.
dom.matrix_world = part_matrix(W, H, 0.0) @ Matrix.Diagonal((1, 1, 4, 1))
bpy.ops.object.shade_flat()

m = bpy.data.materials.new("field")
m.use_nodes = True
N, L = m.node_tree.nodes, m.node_tree.links
bsdf = N["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.5
bsdf.inputs["Coat Weight"].default_value = 0.08
tc = N.new("ShaderNodeTexCoord")
mp = N.new("ShaderNodeMapping")  # object mm -> plate UV
mp.inputs["Scale"].default_value = (1 / W, 1 / H, 0.0)
L.new(tc.outputs["Object"], mp.inputs["Vector"])
tex = N.new("ShaderNodeTexImage")
tex.image = img
tex.interpolation = "Linear"
tex.extension = "EXTEND"
L.new(mp.outputs["Vector"], tex.inputs["Vector"])
ramp = N.new("ShaderNodeValToRGB")
stops = [(0.0, "#440154"), (0.25, "#3b528b"), (0.5, "#21918c"), (0.75, "#5ec962"), (1.0, "#fde725")]  # viridis
cr = ramp.color_ramp
cr.elements[0].position, cr.elements[0].color = stops[0][0], hex_rgb(stops[0][1])
cr.elements[1].position, cr.elements[1].color = stops[-1][0], hex_rgb(stops[-1][1])
for pos, col in stops[1:-1]:
    e = cr.elements.new(pos)
    e.color = hex_rgb(col)
L.new(tex.outputs["Color"], ramp.inputs["Fac"])
L.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
bevel = N.new("ShaderNodeBevel")
bevel.inputs["Radius"].default_value = 0.3 * S
L.new(bevel.outputs["Normal"], bsdf.inputs["Normal"])
dom.data.materials.clear()
dom.data.materials.append(m)

# Port arrows and illustrative streamlines along the real flow path.
arrow([to_world(i0, i0, 0, W, H, 0.6), to_world(i0, i0, 0, W, H, 0.06)], "#33373d",
      radius=0.016, head_len=0.1, head_r=0.045)
arrow([to_world(i1, i1, 0, W, H, 0.06), to_world(i1, i1, 0, W, H, 0.6)], "#33373d",
      radius=0.016, head_len=0.1, head_r=0.045)
lift = 4 * P["electrode_gap"] * S + 0.003
to_w = lambda pts: [to_world(px, py, 0, W, H, lift) for px, py in pts]
line = dict(radius=0.0035, head_len=0.06, head_r=0.02, emissive=True)
# Serpentine trunks: one streamline each, with heads along the passes.
flow_line(to_w(trunk_in), "#ffffff", heads=(0.15, 0.42, 0.7), end_head=False, **line)
flow_line(to_w(trunk_out), "#ffffff", heads=(0.3, 0.58, 0.85), end_head=False, **line)
# Across the felt: front to back between the two open edge passes.
for f in (0.1, 0.3, 0.5, 0.7, 0.9):
    x = ax0 + f * ex
    flow_line(to_w([(x, edge_in_y), (x, edge_out_y)]), "#ffffff", heads=(0.5,), end_head=False, **line)

anchors = {
    "inlet": to_world(i0, i0, 0, W, H, 0.62),
    "outlet": to_world(i1, i1, 0, W, H, 0.62),
    "electrode": to_world(W / 2, H / 2, 0, W, H, 0.0),
    "trunk_in": to_world(W / 2, trunk_in[2][1], 0, W, H, 0.0),
    "trunk_out": to_world(W / 2, trunk_out[-3][1], 0, W, H, 0.0),
}

look(target=(0.0, 0.08, 0.05), elev_deg=42, azim_deg=-24, dist=6.6, lens_mm=55)
studio_lights(center=(0, 0, 0), radius=3.0, key=0.8)
shadow_floor(z=-0.002)
render(sc, "fluid_domain", anchors)
