"""
Shared helpers for the README renders (run inside Blender).

Coordinates: buildabatt exports parts in millimetres with the plate spanning
(0, 0)-(plate_x, plate_y) in XY and thickness along +Z. Scenes use 1 unit =
100 mm, parts centred on the plate centre, stacked along world Z.
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scene_kit import *  # noqa: E402,F401,F403  (kit from .claude/skills/schematic-figure)
from scene_kit import _mat, hex_rgb  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = ROOT / "exampleGeoms"
GEOMETRY = ROOT / "readme_assets" / "geometry"
RAW = ROOT / "readme_assets" / "images" / "raw"
S = 0.01  # mm -> scene units

# One palette for every figure.
COLORS = {
    "end_plate": "#5d6672",
    "cc": "#c98a52",
    "grommet": "#e6e6e3",
    "gasket": "#2f383e",
    "frame": "#ebe8e1",
    "felt": "#3b3d40",
    "separator": "#f2e6b3",
    "aem": "#b98bd1",
    "cem": "#f0b46a",
    "anolyte": "#2f6fd6",
    "catholyte": "#ee7a2f",
    "concentrate": "#1aa39a",
    "diluate": "#8cc63f",
}


def design(name):
    """Part design folder of a build in exampleGeoms/ or readme_assets/geometry/."""
    for base in (EXAMPLES, GEOMETRY):
        d = base / name / "part design files"
        if d.exists():
            return d
        if (base / name / "build_parameters.json").exists():
            return base / name
    raise FileNotFoundError(name)


def params(name):
    return json.loads((design(name) / "build_parameters.json").read_text())


# Physically based finishes, looked up by palette colour so every scene gets the same materials.
#   rough/coat/metallic/transmission: Principled BSDF inputs; bump: fibrous micro-texture strength (0 = none).
FINISH = {
    "end_plate": dict(rough=0.5, coat=0.15),                       # machined polymer plate
    "cc": dict(rough=0.3, metallic=1.0, color="#d0905f"),          # copper current collector
    "grommet": dict(rough=0.6, coat=0.0),                          # rubber grommet
    "gasket": dict(rough=0.75, coat=0.0),                          # elastomer gasket
    "frame": dict(rough=0.35, coat=0.25),                          # polymer flow frame
    "felt": dict(rough=0.9, coat=0.0, bump=1.0),                  # graphite felt
    "separator": dict(rough=0.2, coat=0.3, transmission=0.45),     # membrane / separator film
    "aem": dict(rough=0.2, coat=0.3, transmission=0.45),
    "cem": dict(rough=0.2, coat=0.3, transmission=0.45),
}
_FINISH_BY_COLOR = {COLORS[k]: v for k, v in FINISH.items()}
BEVEL_MM = 0.4  # rounded-edge highlight radius (shading only, the mesh is untouched)


def mat(color, rough=None, coat=None, metallic=None, transmission=None, bump=None, alpha=1.0):
    """Principled material with a bevelled-edge normal; defaults come from FINISH for palette colours."""
    f = dict(_FINISH_BY_COLOR.get(color, {}))
    rough = f.get("rough", 0.4) if rough is None else rough
    coat = f.get("coat", 0.2) if coat is None else coat
    metallic = f.get("metallic", 0.0) if metallic is None else metallic
    transmission = f.get("transmission", 0.0) if transmission is None else transmission
    bump = f.get("bump", 0.0) if bump is None else bump
    key = "m_%s_%.2f_%.2f_%.2f_%.2f_%.2f_%.2f" % (color, rough, coat, metallic, transmission, bump, alpha)
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    b = N["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_rgb(f.get("color", color))
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.15
    b.inputs["Metallic"].default_value = metallic
    b.inputs["Transmission Weight"].default_value = transmission
    b.inputs["Alpha"].default_value = alpha
    bevel = N.new("ShaderNodeBevel")
    bevel.samples = 4
    bevel.inputs["Radius"].default_value = BEVEL_MM * S
    normal = bevel.outputs["Normal"]
    if bump:
        # Fibrous felt: anisotropic noise in world space drives a bump map and a slight tone variation.
        geo = N.new("ShaderNodeNewGeometry")
        mp = N.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (90.0, 300.0, 90.0)
        L.new(geo.outputs["Position"], mp.inputs["Vector"])
        nz = N.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 1.0
        nz.inputs["Detail"].default_value = 8.0
        nz.inputs["Distortion"].default_value = 2.5
        L.new(mp.outputs["Vector"], nz.inputs["Vector"])
        bm = N.new("ShaderNodeBump")
        bm.inputs["Strength"].default_value = bump
        bm.inputs["Distance"].default_value = 0.002
        L.new(nz.outputs["Fac"], bm.inputs["Height"])
        L.new(normal, bm.inputs["Normal"])
        normal = bm.outputs["Normal"]
        tone = N.new("ShaderNodeMixRGB")
        tone.blend_type = "MULTIPLY"
        tone.inputs["Color1"].default_value = hex_rgb(f.get("color", color))
        L.new(nz.outputs["Fac"], tone.inputs["Fac"])
        tone.inputs["Color2"].default_value = (0.55, 0.55, 0.55, 1.0)
        L.new(tone.outputs["Color"], b.inputs["Base Color"])
    L.new(normal, b.inputs["Normal"])
    return m


def photo_setup(width_px, height_px, samples=64):
    """Photographic Cycles scene: transparent film (labels are composited later), soft studio environment."""
    sc = setup(width_px=width_px, height_px=height_px, samples=samples, style="render")
    if os.environ.get("BAB_PREVIEW"):  # quick look-dev: a third of the resolution, few samples
        sc.render.resolution_percentage = 35
        sc.cycles.samples = 12
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.02
    sc.cycles.max_bounces = 6
    sc.cycles.transmission_bounces = 6
    sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
    # Environment: a soft studio dome, brighter overhead than at the horizon, for ambient light and reflections.
    w = sc.world
    N, L = w.node_tree.nodes, w.node_tree.links
    bg = N["Background"]
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs[0])
    ramp = N.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.35
    ramp.color_ramp.elements[0].color = (0.55, 0.57, 0.6, 1)
    ramp.color_ramp.elements[1].position = 0.9
    ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1)
    L.new(sep.outputs["Z"], ramp.inputs["Fac"])
    L.new(ramp.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.3
    return sc


def studio_lights(center=(0.0, 0.0, 0.0), radius=6.0, key=1.0):
    """Large soft key (front-left, high), fill (right), rim (behind) and an overhead softbox, scaled to the scene."""
    c = Vector(center)
    r = radius
    rigs = [  # name, direction from centre, energy per r^2, size factor, casts shadows
        ("key", (-0.55, -0.75, 0.95), 26.0, 0.9, True),
        ("fill", (0.95, -0.45, 0.45), 7.0, 1.2, False),
        ("rim", (0.15, 1.0, 0.75), 12.0, 0.7, False),
        ("top", (0.0, 0.0, 1.0), 9.0, 1.4, True),
    ]
    for name, d, e, size, shadow in rigs:
        loc = c + Vector(d).normalized() * r * 1.6
        bpy.ops.object.light_add(type="AREA", location=loc)
        lt = bpy.context.object
        lt.name = name
        lt.data.energy = 0.42 * e * key * r * r
        lt.data.size = size * r
        lt.data.use_shadow = shadow
        lt.rotation_euler = (c - loc).to_track_quat("-Z", "Y").to_euler()


def import_stl(path):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.ops.wm.stl_import(filepath=str(path))
    obj = bpy.context.selected_objects[0]
    bpy.ops.object.shade_flat()
    return obj


def part_matrix(W, H, z0=0.0, mirror_x=False, mirror_y=False, flip=False, offset=(0.0, 0.0)):
    """Local mm -> world: centred on the plate, scaled, optionally mirrored, lifted to z0."""
    sx = -S if mirror_x else S
    sy = -S if mirror_y else S
    sz = -S if flip else S
    return (Matrix.Translation((offset[0], offset[1], z0))
            @ Matrix.Diagonal((sx, sy, sz, 1.0))
            @ Matrix.Translation((-W / 2, -H / 2, 0)))


def place(path, W, H, z0, color, mirror_x=False, mirror_y=False, flip=False, offset=(0.0, 0.0), **mk):
    obj = import_stl(path)
    obj.matrix_world = part_matrix(W, H, z0, mirror_x, mirror_y, flip, offset)
    obj.data.materials.clear()
    obj.data.materials.append(mat(color, **mk))
    return obj


def to_world(x, y, z, W, H, z0=0.0, mirror_x=False, mirror_y=False, offset=(0.0, 0.0)):
    v = part_matrix(W, H, z0, mirror_x, mirror_y, False, offset) @ Vector((x, y, z))
    return tuple(v)


def slab(cx, cy, w, h, t, W, H, z0, color, offset=(0.0, 0.0), **mk):
    """Box in part mm coordinates (e.g. a felt electrode sitting in the frame window)."""
    c = to_world(cx, cy, t / 2, W, H, z0, offset=offset)
    bpy.ops.mesh.primitive_cube_add(location=c)
    o = bpy.context.object
    o.scale = (w * S / 2, h * S / 2, t * S / 2)
    o.data.materials.append(mat(color, **mk))
    return o


def arrow(points, color, radius=0.018, head_len=0.12, head_r=0.045, emissive=False):
    """Polyline tube ending in a cone head; points in world units."""
    pts = [Vector(p) for p in points]
    tip = pts[-1]
    direction = (pts[-1] - pts[-2]).normalized()
    shaft_end = tip - direction * head_len
    body = pts[:-1] + [shaft_end] if head_len else pts

    curve = bpy.data.curves.new("arrow", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 6
    curve.use_fill_caps = True
    spline = curve.splines.new("POLY")
    spline.points.add(len(body) - 1)
    for sp, p in zip(spline.points, body):
        sp.co = (p.x, p.y, p.z, 1.0)
    obj = bpy.data.objects.new("arrow", curve)
    bpy.context.collection.objects.link(obj)
    m = emission(color, 1.0) if emissive else mat(color, rough=0.3, coat=0.4)
    obj.data.materials.append(m)
    if not head_len:
        return obj, None

    mid = (shaft_end + tip) / 2
    bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=head_r, radius2=0.0, depth=head_len, location=mid)
    cone = bpy.context.object
    cone.rotation_euler = direction.to_track_quat("Z", "Y").to_euler()
    cone.data.materials.append(m)
    return obj, cone


def render(sc, name, anchors=None):
    RAW.mkdir(parents=True, exist_ok=True)
    finish(sc, str(RAW / f"{name}.png"), anchors=anchors or {})


def exploded(design_dir, P, layers, gap, offset=(0.0, 0.0), base_z=0.0):
    """Stack `layers` bottom-to-top with uniform spacing. Each layer is a dict:
      file (relative to design_dir), color, mirror_x/mirror_y (bool),
      fill: colour of a slab filling the active-area window (felt / flow electrode / spacer), or None,
      fill_t: slab thickness in mm (default electrode_gap).
    Returns the list of layer base heights (scene units)."""
    W, H = P["plate_x"], P["plate_y"]
    levels = []
    for k, layer in enumerate(layers):
        z0 = base_z + k * gap
        levels.append(z0)
        place(design_dir / layer["file"], W, H, z0, layer["color"],
              mirror_x=layer.get("mirror_x", False), mirror_y=layer.get("mirror_y", False), offset=offset)
        if layer.get("fill"):
            slab(W / 2, H / 2, P["electrode_x"], P["electrode_y"], layer.get("fill_t", P["electrode_gap"]),
                 W, H, z0, layer["fill"], offset=offset, rough=0.9)
    return levels


def inplane_arrow(points_mm, P, z0, color, lift=0.035, offset=(0.0, 0.0), **kw):
    """Arrow drawn just above a layer, with points given in that part's mm coordinates."""
    W, H = P["plate_x"], P["plate_y"]
    pts = [to_world(x, y, 0, W, H, z0 + lift, offset=offset) for x, y in points_mm]
    return arrow(pts, color, **kw)


def look(target, elev_deg, azim_deg, dist, lens_mm):
    e, a = math.radians(elev_deg), math.radians(azim_deg)
    loc = (target[0] - math.sin(a) * math.cos(e) * dist,
           target[1] - math.cos(a) * math.cos(e) * dist,
           target[2] + math.sin(e) * dist)
    return camera_look(loc=loc, target=target, lens_mm=lens_mm)


def serpentine_centerlines(P, arc_steps=12):
    """Centrelines of the serpentine trunks in anode-frame mm, in flow order. Mirrors SerpentineTrunk in
    buildabatt/manifold_patterns.py (pass count, turn radius, which end each pass turns at).

    inlet:  port -> outermost pass -> ... -> innermost pass, which runs open along the electrode's inlet edge
    outlet: innermost pass along the outlet edge -> ... -> port (the inlet path rotated 180 deg about the plate centre)
    """
    W, H = P["plate_x"], P["plate_y"]
    ex, ey = P["electrode_x"], P["electrode_y"]
    x0, x1 = (W - ex) / 2, (W + ex) / 2
    y_in = (H - ey) / 2 - P.get("distribution_length", 0.0)
    cw, mw = P["serpentine_trunk_channel_width"], P["manifold_max_width"]
    n = max(1, math.ceil(P["serpentine_trunk_total_length"] / ex))
    r = (mw - n * cw) / (2 * (n - 1)) if n > 1 else 0.0
    pitch, rc, ro = cw + 2 * r, r + cw / 2, r + cw
    yc = lambda p: y_in - cw / 2 - p * pitch
    i0 = W * P["port_inset_ratio"]

    pts = [(i0, i0)]
    for p in range(n - 1, -1, -1):
        right = (n - 1 - p) % 2 == 0          # flow direction along this pass
        if p == n - 1:
            xs = x0 if right else x1
        else:
            xs = x0 + ro if right else x1 - ro
        xe = (x1 if right else x0) if p == 0 else (x1 - ro if right else x0 + ro)
        pts += [(xs, yc(p)), (xe, yc(p))]
        if p > 0:                             # U-turn up to the next pass
            cy = yc(p) + pitch / 2
            for k in range(1, arc_steps):
                a = -math.pi / 2 + (math.pi if right else -math.pi) * k / arc_steps
                pts.append((xe + rc * math.cos(a), cy + rc * math.sin(a)))
    inlet = pts
    outlet = [(W - x, H - y) for x, y in reversed(inlet)]
    return inlet, outlet


def flow_line(points, color, radius=0.005, head_len=0.04, head_r=0.014, heads=(0.5,), end_head=True, emissive=False):
    """Streamline: a tube along `points` (world units) with arrowheads part-way along it (fractions of its
    length in `heads`) and, optionally, at its end."""
    pts = [Vector(p) for p in points]
    seg = [(a - b).length for a, b in zip(pts[1:], pts)]
    total = sum(seg)
    body = pts[:-1] + [pts[-1] - (pts[-1] - pts[-2]).normalized() * head_len] if end_head else pts
    tube, _ = arrow(body, color, radius=radius, head_len=0, emissive=emissive)
    m = tube.data.materials[0]

    def cone(base, d):
        bpy.ops.mesh.primitive_cone_add(vertices=40, radius1=head_r, radius2=0.0, depth=head_len,
                                        location=base + d * head_len / 2)
        c = bpy.context.object
        c.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        c.data.materials.append(m)

    for f in heads:
        target, acc = f * total, 0.0
        for a, b, l in zip(pts, pts[1:], seg):
            if acc + l >= target and l > 1e-9:
                d = (b - a).normalized()
                cone(a + d * (target - acc) - d * head_len / 2, d)
                break
            acc += l
    if end_head:
        d = (pts[-1] - pts[-2]).normalized()
        cone(pts[-1] - d * head_len, d)
    return tube
