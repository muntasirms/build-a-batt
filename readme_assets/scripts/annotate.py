"""
Turn the raw Blender renders (readme_assets/images/raw/*.png + anchor JSON)
into the labelled README figures in readme_assets/images/.

    python readme_assets/scripts/annotate.py

Labels are drawn here (not in Blender) so text stays crisp, and leader lines
start at 3D anchor points the render scripts project into the image.
"""
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "readme_assets" / "images" / "raw"
OUT = ROOT / "readme_assets" / "images"
EXAMPLES = ROOT / "exampleGeoms"

BG = (247, 248, 250)
INK = (36, 40, 46)
MUTED = (108, 115, 125)
LINE = (150, 156, 165)
STREAM = {
    "anolyte": (47, 111, 214), "catholyte": (238, 122, 47), "flow_electrode": (111, 129, 150),
    "diluate": (124, 178, 54), "concentrate": (26, 163, 154),
}
SWATCH = {
    "separator": (242, 230, 179), "aem": (185, 139, 209), "cem": (240, 180, 106), "iem": (185, 177, 214),
    "felt": (59, 61, 64),
}


def font(size, bold=False):
    names = ["arialbd.ttf", "DejaVuSans-Bold.ttf"] if bold else ["arial.ttf", "DejaVuSans.ttf"]
    for name in names:
        for base in ("", "C:/Windows/Fonts/", "/usr/share/fonts/truetype/dejavu/", "/Library/Fonts/"):
            try:
                return ImageFont.truetype(base + name, size)
            except OSError:
                continue
    return ImageFont.load_default()


def load(name, pad=70, scale=1.0, solid=200):
    """Raw render cropped to its solid content (+pad), optionally scaled; anchors moved to match.
    Soft floor shadows (partial alpha) extend past the crop, so alpha is feathered to zero over the pad."""
    im = Image.open(RAW / f"{name}.png").convert("RGBA")
    meta = json.loads((RAW / f"{name}.png.json").read_text())
    l, t, r, b = im.getchannel("A").point(lambda a: 255 if a > solid else 0).getbbox()
    l, t, r, b = max(l - pad, 0), max(t - pad, 0), min(r + pad, im.width), min(b + pad, im.height)
    im = im.crop((l, t, r, b))
    w, h = im.size
    ramp = lambda n: [min(1.0, min(i, n - 1 - i) / pad) for i in range(n)]
    fx, fy = ramp(w), ramp(h)
    feather = Image.new("L", (w, h))
    feather.putdata([round(255 * min(x, y)) for y in fy for x in fx])
    im.putalpha(ImageChops.multiply(im.getchannel("A"), feather))
    anchors = {k: ((x - l) * scale, (y - t) * scale) for k, (x, y) in meta["anchors"].items()}
    if scale != 1.0:
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.LANCZOS)
    return im, anchors


class Figure:
    def __init__(self, w, h):
        self.im = Image.new("RGB", (w, h), BG)
        self.d = ImageDraw.Draw(self.im)

    def paste(self, art, anchors, x, y):
        self.im.paste(art, (round(x), round(y)), art)
        return {k: (ax + x, ay + y) for k, (ax, ay) in anchors.items()}

    def text(self, xy, s, size=26, bold=False, fill=INK, anchor="la"):
        self.d.text(xy, s, font=font(size, bold), fill=fill, anchor=anchor)

    def leader(self, start, end, color=LINE):
        self.d.line([start, end], fill=color, width=2)
        r = 5
        self.d.ellipse([start[0] - r, start[1] - r, start[0] + r, start[1] + r], fill=color)

    def swatch(self, x, y, color, label, kind="box", size=24):
        if kind == "line":
            self.d.line([(x, y + size // 2), (x + 34, y + size // 2)], fill=color, width=6)
            tx = x + 46
        else:
            self.d.rounded_rectangle([x, y, x + size, y + size], radius=4, fill=color, outline=LINE)
            tx = x + size + 10
        self.text((tx, y + size // 2), label, size=23, fill=INK, anchor="lm")
        return tx + self.d.textlength(label, font=font(23)) + 34

    def save(self, name):
        path = OUT / f"{name}.png"
        self.im.save(path, optimize=True)
        print(f"wrote {path.relative_to(ROOT)} ({path.stat().st_size / 1e3:.0f} kB)")


def params(name):
    for base in (EXAMPLES / name / "part design files", ROOT / "readme_assets" / "geometry" / name):
        if (base / "build_parameters.json").exists():
            return json.loads((base / "build_parameters.json").read_text())
    raise FileNotFoundError(name)


# ── 1. Exploded stack ─────────────────────────────────────────────────────────
def stack():
    art, A = load("stack_exploded", scale=0.72)
    labels = [
        ("End plate", None),
        ("Current collector", "grommets seal the electrolyte ports"),
        ("Gasket", None),
        ("Anode flow frame", "graphite felt electrode in the window"),
        ("Gasket", None),
        ("Separator / membrane", None),
        ("Gasket", None),
        ("Cathode flow frame", "the same part, flipped"),
        ("Gasket", None),
        ("Current collector", "grommets seal the electrolyte ports"),
        ("End plate", None),
    ]
    W, H = 1500, art.height + 150
    f = Figure(W, H)
    A = f.paste(art, A, 40, 40)
    col = 40 + art.width + 90
    for k, (title, sub) in enumerate(labels):
        ax, ay = A[f"part{k}"]
        f.leader((ax + 6, ay), (col - 14, ay))
        if sub:
            f.text((col, ay - 2), title, size=27, bold=True, anchor="ls")
            f.text((col, ay + 6), sub, size=22, fill=MUTED, anchor="lt")
        else:
            f.text((col, ay), title, size=27, bold=title != "Gasket", fill=INK if title != "Gasket" else MUTED, anchor="lm")
    for key, text, dx in [("anolyte_in", "anolyte in", -14), ("catholyte_in", "catholyte in", -14),
                          ("anolyte_out", "anolyte out", 14), ("catholyte_out", "catholyte out", 14)]:
        x, y = A[key]
        stream = STREAM["anolyte" if key.startswith("anolyte") else "catholyte"]
        f.text((x + dx, y + (18 if key.endswith("_in") else -8)), text, size=23, bold=True, fill=stream,
               anchor="ra" if dx < 0 else "la")
    y = H - 70
    x = f.swatch(col, y, STREAM["anolyte"], "Anolyte stream", kind="line")
    f.swatch(x, y, STREAM["catholyte"], "Catholyte stream", kind="line")
    f.save("stack_exploded")


# ── 2. Flow across the anode and cathode ───────────────────────────────────────
def flow_paths():
    art, A = load("flow_paths", scale=0.72)
    W, H = art.width + 80, art.height + 250
    f = Figure(W, H)
    A = f.paste(art, A, 40, 110)
    for name, title, sub in [("anode", "Anode flow frame", "anolyte crosses the felt front to back"),
                             ("cathode", "Cathode flow frame", "same part flipped: catholyte runs back to front")]:
        x = A[f"{name}_label"][0]
        f.text((x, 34), title, size=30, bold=True, anchor="ma")
        f.text((x, 72), sub, size=22, fill=MUTED, anchor="ma")
        ix, iy = A[f"{name}_in"]
        ox, oy = A[f"{name}_out"]
        color = STREAM["anolyte" if name == "anode" else "catholyte"]
        f.text((ix, iy - 6), "in", size=24, bold=True, fill=color, anchor="ms")
        f.text((ox, oy - 6), "out", size=24, bold=True, fill=color, anchor="ms")
    mx, my = A["anode_trunk"]
    ly = H - 96
    f.leader((mx, my + 4), (mx, ly - 8))
    f.text((mx - 40, ly), "Serpentine trunk: a long, narrow through-cut channel", size=23, fill=MUTED, anchor="la")
    f.text((mx - 40, ly + 32), "whose last pass feeds the whole electrode edge", size=23, fill=MUTED, anchor="la")
    f.save("flow_paths")


# ── 3. Fluid domain for simulation ────────────────────────────────────────────
def fluid_domain():
    art, A = load("fluid_domain", scale=0.52)
    W, H = max(art.width + 330, 1240), art.height + 150
    f = Figure(W, H)
    A = f.paste(art, A, 30, 40)
    for key, text in [("inlet", "inlet"), ("outlet", "outlet")]:
        x, y = A[key]
        f.text((x, y - 8), text, size=24, bold=True, anchor="ms")
    # Colour bar (viridis), labelled as illustrative.
    stops = [(68, 1, 84), (59, 82, 139), (33, 145, 140), (94, 201, 98), (253, 231, 37)]
    bx, by, bw, bh = W - 230, 130, 34, art.height - 200
    for i in range(bh):
        t = 1 - i / (bh - 1)
        seg = min(int(t * 4), 3)
        u = t * 4 - seg
        c = tuple(round(stops[seg][j] + (stops[seg + 1][j] - stops[seg][j]) * u) for j in range(3))
        f.d.line([(bx, by + i), (bx + bw, by + i)], fill=c)
    f.d.rectangle([bx, by, bx + bw, by + bh], outline=LINE)
    f.text((bx + bw + 12, by), "1.0", size=22, anchor="lm")
    f.text((bx + bw + 12, by + bh), "0.0", size=22, anchor="lm")
    f.text((bx - 6, by - 78), "Pressure", size=24, bold=True)
    f.text((bx - 6, by - 48), "normalised", size=22, fill=MUTED)
    f.text((30, H - 96), "Exported fluid domain of one 200 mm electrode stream with serpentine trunks (thickness exaggerated 4×).", size=23)
    f.text((30, H - 60), "Colours and streamlines are illustrative, not a simulation result: mesh the STEP in COMSOL or a CFD tool.",
           size=21, fill=MUTED)
    f.save("fluid_domain")


# ── 4. Sizes ──────────────────────────────────────────────────────────────────
def sizes():
    art, A = load("sizes", scale=0.8)
    W, H = art.width + 60, art.height + 190
    f = Figure(W, H)
    A = f.paste(art, A, 30, 20)
    for k, name in enumerate(["MIT Gen2", "FBRC Large Format", "Big Stack"]):
        P = params(name)
        x, _ = A[f"size{k}_base"]
        area = P["electrode_x"] * P["electrode_y"] / 100
        y = art.height + 40
        f.text((x, y), f"{P['plate_x']:g} mm plate", size=28, bold=True, anchor="ma")
        f.text((x, y + 40), f"{area:,.0f} cm² electrode", size=24, anchor="ma")
        f.text((x, y + 74), f"“{name}” preset", size=22, fill=MUTED, anchor="ma")
    f.save("sizes")


# ── 5. Architectures ──────────────────────────────────────────────────────────
def architectures():
    art, A = load("architectures", scale=1.0)
    W, H = max(art.width + 60, 1500), art.height + 300
    f = Figure(W, H)
    A = f.paste(art, A, (W - art.width) / 2, 20)
    titles = [("Redox flow battery", "2 streams"),
              ("Flow capacitive deionization", "3 streams"),
              ("Flow capacitive deionization", "4 streams")]
    y = art.height + 36
    for c, (title, sub) in enumerate(titles):
        x, _ = A[f"core{c}_base"]
        f.text((x, y), title, size=25, bold=True, anchor="ma")
        f.text((x, y + 34), sub, size=23, fill=MUTED, anchor="ma")
    y += 100
    x = 60
    for key, label in [("anolyte", "Anolyte"), ("catholyte", "Catholyte"), ("flow_electrode", "Flow electrode"),
                       ("diluate", "Diluate (desalinated)"), ("concentrate", "Concentrate")]:
        x = f.swatch(x, y, STREAM[key], label, kind="line")
    y += 46
    x = 60
    for key, label in [("felt", "Electrode chamber"), ("separator", "Separator"), ("aem", "AEM"),
                       ("cem", "CEM"), ("iem", "Ion-exchange membrane")]:
        x = f.swatch(x, y, SWATCH[key], label)
    f.text((60, y + 56), "Cell cores only: gaskets, current collectors and end plates hidden. 200 mm plates.",
           size=21, fill=MUTED)
    f.save("architectures")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    stack()
    flow_paths()
    fluid_domain()
    sizes()
    architectures()
