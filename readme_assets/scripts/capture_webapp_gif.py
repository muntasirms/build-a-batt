"""
Record the webapp demo GIFs used in the top-level README:

    readme_assets/images/webapp_scale.gif     scale a lab cell up to 400 mm, then down to 60 mm
    readme_assets/images/webapp_hardware.gif  import a build file, resize bolts and ports, add hose barbs, generate
    readme_assets/images/webapp_build.gif     step through the build guide for the generated parts

The designer is driven with Playwright. A frame is captured after each scripted
step (not on a timer), each frame gets a caption bar, and ffmpeg turns the frames
into a palette-optimised GIF. A drawn cursor shows where each click lands.

Requires: pip install playwright pillow ; Chrome or Edge installed ; ffmpeg on PATH.
Run from the repository root:
    python readme_assets/scripts/capture_webapp_gif.py            # all three
    python readme_assets/scripts/capture_webapp_gif.py scale      # just one: scale, hardware or build
The CAD generation wait is not recorded.
"""
import io
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
IMAGES = ROOT / "readme_assets" / "images"
EXAMPLE_JSON = ROOT / "exampleGeoms" / "FBRC Large Format" / "part design files" / "build_parameters.json"
PORT = 8765
URL = f"http://127.0.0.1:{PORT}/"
VIEW = {"width": 1280, "height": 800}
OUT_WIDTH = 960
CAPTION_H = 58

FONT_DIRS = [Path("C:/Windows/Fonts"), Path("/usr/share/fonts/truetype/dejavu"), Path("/Library/Fonts")]


def font(names, size):
    for d in FONT_DIRS:
        for n in names:
            if (d / n).exists():
                return ImageFont.truetype(str(d / n), size)
    return ImageFont.load_default()


CAPTION_FONT = font(["seguisb.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"], 24)
STEP_FONT = font(["consolab.ttf", "DejaVuSansMono-Bold.ttf", "Menlo.ttc"], 18)

# A drawn cursor (headless screenshots have none). It moves into an open <dialog>
# so it stays above the modal top layer.
CURSOR_JS = """
window.__demoCursor = (x, y, down) => {
  let c = document.getElementById('demo-cursor');
  if (!c) {
    c = document.createElement('div');
    c.id = 'demo-cursor';
    c.innerHTML = '<div class="ring"></div><svg width="26" height="26" viewBox="0 0 26 26"><path d="M3 2 L3 21 L8.5 16 L12 24 L15.5 22.5 L12 14.8 L19.5 14.8 Z" fill="#fff" stroke="#111" stroke-width="1.6" stroke-linejoin="round"/></svg>';
    c.style.cssText = 'position:fixed;left:0;top:0;width:26px;height:26px;pointer-events:none;z-index:2147483647;transform:translate(-3px,-2px)';
    const st = document.createElement('style');
    st.textContent = '#demo-cursor .ring{position:absolute;left:-13px;top:-14px;width:30px;height:30px;border-radius:50%;border:3px solid #4cd07a;opacity:0;transform:scale(.4);transition:all .15s}#demo-cursor.down .ring{opacity:1;transform:scale(1)}';
    document.head.appendChild(st);
  }
  const host = document.querySelector('dialog[open]') || document.body;
  if (c.parentElement !== host) host.appendChild(c);
  c.style.left = x + 'px';
  c.style.top = y + 'px';
  c.classList.toggle('down', !!down);
};
"""


class Demo:
    """Scripted interaction that captures one frame per step."""

    def __init__(self, page, folder: Path, name: str):
        self.page, self.folder, self.name = page, folder, name
        self.frames = []            # (png path, seconds)
        self.caption = ""
        self.step = 0
        self.pos = (VIEW["width"] * 0.6, VIEW["height"] * 0.55)

    # ── capture ─────────────────────────────────────────────────────────────
    def say(self, text):
        self.step += 1
        self.caption = text

    def snap(self, seconds=0.12):
        shot = Image.open(io.BytesIO(self.page.screenshot())).convert("RGB")
        frame = Image.new("RGB", (shot.width, shot.height + CAPTION_H), (12, 13, 15))
        frame.paste(shot, (0, CAPTION_H))
        d = ImageDraw.Draw(frame)
        d.line([(0, CAPTION_H - 1), (shot.width, CAPTION_H - 1)], fill=(44, 46, 51))
        if self.caption:
            chip = f"{self.step}"
            d.rounded_rectangle([20, 14, 50, 44], radius=8, fill=(31, 58, 40))
            cw = d.textlength(chip, font=STEP_FONT)
            d.text((35 - cw / 2, 18), chip, font=STEP_FONT, fill=(207, 243, 218))
            d.text((64, 13), self.caption, font=CAPTION_FONT, fill=(236, 237, 238))
        path = self.folder / f"{self.name}_{len(self.frames):04d}.png"
        frame.save(path)
        self.frames.append((path, seconds))

    def hold(self, seconds):
        self.snap(seconds)

    # ── cursor and input ────────────────────────────────────────────────────
    def _cursor(self, x, y, down=False):
        self.page.evaluate("([x, y, d]) => window.__demoCursor(x, y, d)", [x, y, down])

    def move_to(self, locator, steps=7):
        locator.scroll_into_view_if_needed()
        box = locator.bounding_box()
        tx, ty = box["x"] + min(box["width"] * 0.5, 60), box["y"] + box["height"] * 0.55
        sx, sy = self.pos
        for i in range(1, steps + 1):
            t = i / steps
            e = t * t * (3 - 2 * t)
            self._cursor(sx + (tx - sx) * e, sy + (ty - sy) * e)
            self.snap(0.045)
        self.pos = (tx, ty)
        self.page.mouse.move(tx, ty)

    def click(self, locator, after=0.5, show=0.3):
        self.move_to(locator)
        self._cursor(*self.pos, down=True)
        self.snap(0.1)
        locator.click()
        self._cursor(*self.pos, down=False)
        self.page.wait_for_timeout(int(after * 1000))
        if show:
            self.snap(show)

    def fill(self, selector, value, settle=0.75, show=0.55):
        loc = self.page.locator(selector)
        self.click(loc, after=0.05, show=0)
        loc.select_text()
        self.snap(0.2)
        loc.fill(str(value))
        self.page.wait_for_timeout(int(settle * 1000))   # live geometry check
        self.snap(show)

    def button(self, name, **kw):
        return self.page.get_by_role("button", name=name, **kw)

    # ── output ──────────────────────────────────────────────────────────────
    def write_gif(self, out: Path, fps=12):
        listing = self.folder / f"{self.name}.txt"
        lines = []
        for path, seconds in self.frames:
            lines += [f"file '{path.as_posix()}'", f"duration {seconds:.3f}"]
        lines.append(f"file '{self.frames[-1][0].as_posix()}'")
        listing.write_text("\n".join(lines))
        vf = (f"fps={fps},scale={OUT_WIDTH}:-1:flags=lanczos,split[a][b];"
              "[a]palettegen=max_colors=192:stats_mode=full[p];"
              "[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(listing),
                        "-vf", vf, "-loop", "0", str(out)], check=True)
        total = sum(s for _, s in self.frames)
        print(f"wrote {out.relative_to(ROOT)}  {len(self.frames)} frames, {total:.0f} s, {out.stat().st_size / 1e6:.1f} MB")


# ── Scenarios ───────────────────────────────────────────────────────────────

def scale_demo(page, folder):
    """Lab cell -> 200 mm pilot cell (recipe) -> 400 mm by hand -> clamping recipe -> 3D -> 60 mm."""
    d = Demo(page, folder, "scale")
    page.goto(URL)
    page.wait_for_selector(".welcome-inner")
    page.wait_for_timeout(800)

    d.say("Start from a proven cell: the MIT Gen2 lab cell, 80 mm plate, 16 cm²")
    d.hold(1.6)
    d.click(d.button("MIT Gen2"), after=1.2)
    d.hold(1.4)

    d.say("Scale up with a recipe: 80 mm lab cell to a 200 mm pilot cell")
    d.click(d.button("Recipes"), after=0.4)
    d.click(d.button("Scale up from a lab cell"), after=0.3)
    d.hold(2.6)
    d.click(d.button("Apply"), after=1.0)
    d.hold(1.6)

    d.say("Keep going by hand: 400 mm plate, 676 cm² electrode, 15 mm ports")
    d.fill("#f-plate_x", 400)
    d.fill("#f-plate_y", 400)
    d.fill("#f-electrode_x", 260)
    d.fill("#f-electrode_y", 260)
    d.fill("#f-liquid_port_diameter", 15)
    d.hold(1.2)

    d.say("A big cell needs even clamping: more bolts, thicker end plates")
    d.click(d.button("Recipes"), after=0.4)
    d.click(d.button("Clamp a large cell evenly"), after=0.3)
    d.hold(2.2)
    d.click(d.button("Apply"), after=1.0)
    d.hold(1.0)

    d.say("Check every layer of the stack in 3D")
    d.click(d.button("3D stack", exact=True), after=3.0)
    d.hold(2.4)

    d.say("Or scale down: a 60 mm cell with 9 cm² of electrode, M3 bolts, 5 mm ports")
    d.click(d.button("Plan", exact=True), after=0.6)
    # Shrink the electrode and hardware before the plate, so every step stays a valid cell.
    d.fill("#f-electrode_x", 30, show=0.35)
    d.fill("#f-electrode_y", 30)
    d.fill("#f-liquid_port_diameter", 5, show=0.35)
    d.fill("#f-bolts_per_side", 2, show=0.35)
    d.fill("#f-bolt_diameter", 3.3, show=0.35)
    d.fill("#f-plate_x", 60, show=0.35)
    d.fill("#f-plate_y", 60, show=1.0)
    d.say("Narrow the manifolds to suit the small plate")
    d.click(page.locator("summary", has_text="Flow distribution"), after=0.4)
    d.fill("#f-manifold_max_width", 8, show=0.35)
    d.fill("#f-manifold_min_width", 5)
    d.hold(2.6)
    return d


def hardware_demo(page, folder):
    """Import an existing build file, fit it to M5 bolts and smaller tubing with hose barbs, generate."""
    d = Demo(page, folder, "hardware")
    page.goto(URL)
    page.wait_for_selector(".welcome-inner")
    page.wait_for_timeout(800)

    d.say("Open an existing build_parameters.json")
    d.hold(1.0)
    d.click(d.button("Import JSON").last, after=0.4)
    page.locator("#json-text").fill(EXAMPLE_JSON.read_text(encoding="utf-8"))
    page.wait_for_timeout(200)
    d.hold(1.6)
    d.click(d.button("Import", exact=True), after=1.4)
    d.hold(1.4)

    d.say("Resize the bolt pattern for the M5 bolts you have")
    d.fill("#f-bolts_per_side", 4)
    d.fill("#f-bolt_diameter", 5.3)
    d.hold(1.2)

    d.say("Match the ports to your tubing")
    d.fill("#f-liquid_port_diameter", 8)
    d.hold(1.0)

    d.say("Print hose barbs into the end plate, sized to the tubing")
    d.click(page.locator("summary", has_text="Ports & hose barbs"), after=0.4)
    d.click(page.locator(".switch"), after=0.8)
    d.fill("#f-barb_stem_radius", 3.6)
    d.fill("#f-barb_outer_radius", 4.6)
    d.fill("#f-barb_inner_radius", 2.5)
    d.hold(1.4)

    d.say("Generate every part: DXF, STEP, STL, fluid domains and a BOM")
    d.click(page.locator(".panel-footer .btn-primary"), after=0.8)
    d.hold(1.2)
    page.wait_for_selector("text=Your stack is ready to make", timeout=300_000)
    page.wait_for_function("document.querySelector('.part-row') !== null", timeout=60_000)
    page.wait_for_timeout(3500)
    d.hold(2.0)

    d.say("Explode the stack and check the barbs and the bolt pattern")
    rng = page.locator("#explode-range")
    d.move_to(rng)
    for v in range(8, 31, 2):
        rng.fill(str(v))
        page.wait_for_timeout(60)
        d.snap(0.09)
    d.hold(1.2)
    d.click(page.locator("label[for='part-bolts']"), after=0.6)
    d.hold(2.6)
    return d


def build_demo(page, folder):
    """Continue from the hardware demo: step through the build guide."""
    d = Demo(page, folder, "build")
    page.locator("#explode-range").fill("14")   # a tighter stack reads better step by step
    page.wait_for_timeout(300)
    d.say("Follow the build guide for the parts you just generated")
    d.hold(0.8)
    d.click(d.button("Open the build guide"), after=1.6)
    d.hold(2.4)
    nxt = d.button("Next", exact=True)
    d.move_to(nxt)
    for i in range(14):
        d._cursor(*d.pos, down=True)
        nxt.click()
        d._cursor(*d.pos, down=False)
        page.wait_for_timeout(900)
        if i == 2:
            d.say("Each step adds one layer: plates, grommets, gaskets, frames, membranes")
        d.snap(1.5 if i in (1, 2, 3) else 1.0)
    d.say("Then clamp the stack and leak-test it with water")
    jump = page.locator(".step-list button", has_text="Clamp the stack")
    d.click(jump, after=1.6)
    d.hold(2.6)
    return d


SCENARIOS = {"scale": scale_demo, "hardware": hardware_demo, "build": build_demo}


def wait_for_server(server, log_path):
    for _ in range(120):  # up to 60 s; the build123d import is slow
        try:
            urllib.request.urlopen(URL, timeout=1)
            return
        except Exception:
            if server.poll() is not None:
                sys.exit("server exited:\n" + log_path.read_text())
            time.sleep(0.5)
    sys.exit("server did not start")


def main():
    wanted = sys.argv[1:] or list(SCENARIOS)
    if "build" in wanted and "hardware" not in wanted:
        wanted.insert(wanted.index("build"), "hardware")   # the guide needs generated parts
    folder = Path(tempfile.mkdtemp(prefix="bab_gif_"))
    log_path = folder / "server.log"
    log = open(log_path, "w")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)], cwd=ROOT,
                              stdout=log, stderr=subprocess.STDOUT)
    try:
        wait_for_server(server, log_path)
        with sync_playwright() as pw:
            browser = None
            for channel in ("chrome", "msedge", None):
                try:
                    browser = pw.chromium.launch(channel=channel) if channel else pw.chromium.launch()
                    break
                except Exception:
                    continue
            page = None
            for name in [n for n in SCENARIOS if n in wanted]:
                if name != "build" or page is None:
                    ctx = browser.new_context(viewport=VIEW, device_scale_factor=1)   # fresh storage: starts on the welcome page
                    ctx.add_init_script(CURSOR_JS)
                    page = ctx.new_page()
                demo = SCENARIOS[name](page, folder)
                demo.write_gif(IMAGES / f"webapp_{name}.gif")
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=10)
        log.close()
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    main()
