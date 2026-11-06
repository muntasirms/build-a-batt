"""
The exported fluid domain (flow_field_fluid_domain.step, the wetted volume of
one 200 mm electrode stream) coloured with an ILLUSTRATIVE field, to show the
kind of COMSOL / CFD study the export is meant for. The colours are not a
simulation result: they are a smooth function of position (depletion along
the flow direction, slightly faster far from the inlet side).

    blender -b --factory-startup -P readme_assets/scripts/blender/render_fluid_domain.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: F401,F403

NAME = "FBRC Large Format"
P = params(NAME)
W, H = P["plate_x"], P["plate_y"]
ey = P["electrode_y"]
ay0 = (H - ey) / 2

# Photographic render: this image stands on its own, like a solver's results view.
sc = setup(width_px=2000, height_px=1250, samples=96, style="render")

dom = import_stl(GEOMETRY / "fluid_domains" / "fbrc_200mm_electrode_stream.stl")
# Thin sheet (1 mm): exaggerate thickness x4 so the domain reads as a volume.
dom.matrix_world = part_matrix(W, H, 0.0) @ Matrix.Diagonal((1, 1, 4, 1))
bpy.ops.object.shade_flat()

m = bpy.data.materials.new("field")
m.use_nodes = True
nt = m.node_tree
N, L = nt.nodes, nt.links
bsdf = N["Principled BSDF"]
bsdf.inputs["Roughness"].default_value = 0.45
tc = N.new("ShaderNodeTexCoord")
sep = N.new("ShaderNodeSeparateXYZ")
L.new(tc.outputs["Object"], sep.inputs[0])


def math_node(op, a, b=None, clamp=False):
    n = N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
    for idx, v in enumerate((a, b)):
        if v is None:
            continue
        if isinstance(v, (int, float)):
            n.inputs[idx].default_value = v
        else:
            L.new(v, n.inputs[idx])
    return n.outputs[0]


# Object coordinates are the STL's millimetres. yn: 0 at the inlet edge of the electrode, 1 at the outlet edge.
yn = math_node("DIVIDE", math_node("SUBTRACT", sep.outputs["Y"], ay0), ey, clamp=True)
xn = math_node("DIVIDE", sep.outputs["X"], W, clamp=True)
# depletion = yn * (0.75 + 0.25 * xn) ; field = 1 - depletion
dep = math_node("MULTIPLY", yn, math_node("ADD", 0.75, math_node("MULTIPLY", xn, 0.25)))
field = math_node("SUBTRACT", 1.0, dep, clamp=True)

ramp = N.new("ShaderNodeValToRGB")
stops = [(0.0, "#440154"), (0.25, "#3b528b"), (0.5, "#21918c"), (0.75, "#5ec962"), (1.0, "#fde725")]  # viridis
cr = ramp.color_ramp
cr.elements[0].position, cr.elements[0].color = stops[0][0], hex_rgb(stops[0][1])
cr.elements[1].position, cr.elements[1].color = stops[-1][0], hex_rgb(stops[-1][1])
for pos, col in stops[1:-1]:
    e = cr.elements.new(pos); e.color = hex_rgb(col)
L.new(field, ramp.inputs["Fac"])
L.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
dom.data.materials.clear()
dom.data.materials.append(m)

i0, i1 = W * P["port_inset_ratio"], W * (1 - P["port_inset_ratio"])
arrow([to_world(i0, i0, 0, W, H, 0.6), to_world(i0, i0, 0, W, H, 0.06)], "#33373d", radius=0.016, head_len=0.1, head_r=0.045)
arrow([to_world(i1, i1, 0, W, H, 0.06), to_world(i1, i1, 0, W, H, 0.6)], "#33373d", radius=0.016, head_len=0.1, head_r=0.045)
# Illustrative streamlines: inlet -> inlet trunk -> across the electrode -> outlet trunk -> outlet.
ex = P["electrode_x"]
ax0 = (W - ex) / 2
ay1 = (H + ey) / 2
lift = 4 * P["plate_z_flow"] * S + 0.004
to_w = lambda pts: [to_world(px, py, 0, W, H, lift) for px, py in pts]
for f in (0.12, 0.31, 0.5, 0.69, 0.88):
    x = ax0 + f * ex
    first = [(i0, i0), (i0 + 0.5 * (x - i0), ay0 - 6), (x, ay0 + 4), (x, ay0 + 0.5 * ey)]
    second = [(x, ay0 + 0.5 * ey), (x, ay1 - 4), (x + 0.5 * (i1 - x), ay1 + 6), (i1, i1)]
    arrow(to_w(first), "#ffffff", radius=0.0045, head_len=0.05, head_r=0.016, emissive=True)
    arrow(to_w(second), "#ffffff", radius=0.0045, head_len=0, emissive=True)

anchors = {
    "inlet": to_world(i0, i0, 0, W, H, 0.62),
    "outlet": to_world(i1, i1, 0, W, H, 0.62),
    "electrode": to_world(W / 2, H / 2, 0, W, H, 0.0),
}

look(target=(0.0, 0.08, 0.05), elev_deg=40, azim_deg=-24, dist=6.6, lens_mm=55)
soft_lights(key=300, fill=120, rim=150)
shadow_floor(z=-0.002)
render(sc, "fluid_domain", anchors)
