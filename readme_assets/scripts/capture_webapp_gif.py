"""
Record readme_assets/images/webapp_demo.gif: the webapp driven by a script
(pick a preset, edit dimensions with the live wireframe updating, switch cell
architecture, switch the manifold trunk to a serpentine channel, generate,
explode and orbit the 3D assembly).

Requires: pip install playwright pillow ; Chrome or Edge installed ; ffmpeg on PATH.
Run from the repository root:
    python readme_assets/scripts/capture_webapp_gif.py
The CAD generation wait is not recorded (capture pauses while the server works).
"""
import asyncio
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "readme_assets" / "images" / "webapp_demo.gif"
PORT = 8765
URL = f"http://127.0.0.1:{PORT}/"
VIEW = {"width": 1440, "height": 860}
FPS = 8


class Recorder:
    def __init__(self, page, folder: Path):
        self.page, self.folder, self.n, self.on = page, folder, 0, False

    async def run(self):
        while True:
            if self.on:
                t = time.perf_counter()
                await self.page.screenshot(path=str(self.folder / f"f{self.n:05d}.png"))
                self.n += 1
                await asyncio.sleep(max(0.0, 1 / FPS - (time.perf_counter() - t)))
            else:
                await asyncio.sleep(0.05)


async def type_into(page, selector, text):
    await page.click(selector, click_count=3)
    await page.keyboard.type(text, delay=140)
    await page.dispatch_event(selector, "change")
    await page.wait_for_timeout(500)


async def drive(page, rec):
    await page.goto(URL)
    await page.wait_for_load_state("networkidle")
    await page.wait_for_timeout(1500)
    rec.on = True
    await page.wait_for_timeout(1200)

    await page.click("button[onclick=\"applyPreset('FBRC Large Format')\"]")
    await page.wait_for_timeout(1500)

    # Resize the cell; the wireframe follows every edit.
    await page.click("summary:has-text('Cell Dimensions')")
    await page.wait_for_timeout(700)
    await type_into(page, "#plate_x", "260")
    await type_into(page, "#plate_y", "260")
    await type_into(page, "#electrode_x", "180")
    await type_into(page, "#electrode_y", "180")
    await page.wait_for_timeout(800)

    # Switch architecture: 3-stream FCDI adds the middle chamber and orthogonal ports.
    await page.select_option("#cell_architecture", "fcdi_3")
    await page.dispatch_event("#cell_architecture", "change")
    await page.wait_for_timeout(1800)
    await page.select_option("#cell_architecture", "battery")
    await page.dispatch_event("#cell_architecture", "change")
    await page.wait_for_timeout(1200)

    # Switch the manifold trunk to a serpentine channel, then lengthen its path (the wireframe redraws each time).
    await page.click("summary:has-text('Cell Dimensions')")          # collapse, so the manifold section is in view
    await page.click("#electrode-manifold-title")
    await page.wait_for_timeout(600)
    await page.locator("#trunk_geometry").scroll_into_view_if_needed()
    await page.wait_for_timeout(500)
    await page.select_option("#trunk_geometry", "serpentine")
    await page.dispatch_event("#trunk_geometry", "change")
    await page.wait_for_timeout(1800)
    await type_into(page, "#serpentine_trunk_total_length", "400")
    await page.wait_for_timeout(1500)

    # Generate (the CAD export takes a while server-side: do not record the wait).
    await page.click("#generate-btn")
    await page.wait_for_timeout(700)
    rec.on = False
    await page.wait_for_selector("#loading", state="hidden", timeout=300_000)
    await page.wait_for_timeout(2500)

    # The viewer orbits a fixed point and does not auto-fit an exploded stack, so (off camera) frame the
    # view on the fully exploded assembly, as a user would by panning, then reset the slider.
    explode = "(el, v) => { el.value = v; el.dispatchEvent(new Event('input')); }"
    await page.eval_on_selector("#explode-slider", explode, 40)
    await page.wait_for_timeout(300)
    await page.evaluate("""() => {
        const box = new THREE.Box3();
        loadedMeshes.forEach(m => box.expandByObject(m));
        const c = box.getCenter(new THREE.Vector3());
        const r = box.getSize(new THREE.Vector3()).length();
        const dir = camera.position.clone().sub(controls.target).normalize();
        controls.target.copy(c);
        camera.position.copy(c.clone().add(dir.multiplyScalar(r * 1.3)));
        controls.update();
    }""")
    await page.eval_on_selector("#explode-slider", explode, 0)
    await page.wait_for_timeout(600)
    rec.on = True
    await page.wait_for_timeout(800)

    viewer = await page.query_selector("#viewer canvas") or await page.query_selector("canvas")
    box = await viewer.bounding_box()
    cx, cy = box["x"] + box["width"] * 0.5, box["y"] + box["height"] * 0.5
    await page.mouse.move(cx, cy)
    for v in list(range(0, 41, 3)):
        await page.eval_on_selector("#explode-slider",
                                    "(el, v) => { el.value = v; el.dispatchEvent(new Event('input')); }", v)
        await page.wait_for_timeout(110)
    await page.wait_for_timeout(600)
    await page.mouse.down()
    for k in range(24):
        await page.mouse.move(cx + k * 7, cy)
        await page.wait_for_timeout(60)
    await page.mouse.up()
    await page.wait_for_timeout(1800)
    rec.on = False


async def main():
    frames = Path(tempfile.mkdtemp(prefix="bab_gif_"))
    log = open(frames / "server.log", "w")
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(PORT)], cwd=ROOT,
                              stdout=log, stderr=subprocess.STDOUT)
    try:
        for _ in range(120):  # wait up to 60 s for the server (build123d import is slow)
            try:
                urllib.request.urlopen(URL, timeout=1)
                break
            except Exception:
                if server.poll() is not None:
                    log.close()
                    sys.exit("server exited:\n" + (frames / "server.log").read_text())
                await asyncio.sleep(0.5)
        async with async_playwright() as pw:
            browser = None
            for channel in ("chrome", "msedge", None):
                try:
                    browser = await pw.chromium.launch(channel=channel) if channel else await pw.chromium.launch()
                    break
                except Exception:
                    continue
            page = await browser.new_page(viewport=VIEW, device_scale_factor=1)
            rec = Recorder(page, frames)
            task = asyncio.create_task(rec.run())
            await drive(page, rec)
            task.cancel()
            await browser.close()
        print(f"captured {rec.n} frames")
        OUT.parent.mkdir(parents=True, exist_ok=True)
        vf = f"fps={FPS},scale=1000:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=160:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames / "f%05d.png"),
                        "-vf", vf, "-loop", "0", str(OUT)], check=True)
        print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1e6:.1f} MB)")
    finally:
        server.terminate()
        server.wait(timeout=10)
        log.close()
        shutil.rmtree(frames, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
