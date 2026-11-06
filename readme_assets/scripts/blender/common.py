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


def mat(color, rough=0.45, coat=0.2, alpha=1.0):
    m = _mat("m_" + color, **{"Base Color": hex_rgb(color), "Roughness": rough, "Coat Weight": coat})
    if alpha < 1.0:
        m.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = alpha
    return m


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
      fill_t: slab thickness in mm (default plate_z_flow).
    Returns the list of layer base heights (scene units)."""
    W, H = P["plate_x"], P["plate_y"]
    levels = []
    for k, layer in enumerate(layers):
        z0 = base_z + k * gap
        levels.append(z0)
        place(design_dir / layer["file"], W, H, z0, layer["color"],
              mirror_x=layer.get("mirror_x", False), mirror_y=layer.get("mirror_y", False), offset=offset)
        if layer.get("fill"):
            slab(W / 2, H / 2, P["electrode_x"], P["electrode_y"], layer.get("fill_t", P["plate_z_flow"]),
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
