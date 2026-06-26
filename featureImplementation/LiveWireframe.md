# Memo: Implementing the 2D Wireframe Digital Twin (Webapp)

**To:** Implementation Team
**From:** Design/Architecture
**Date:** 2026-06-25
**Re:** Live wireframe preview for the existing HTML/Three.js frontend

---

## Goal

Show a fast, approximate preview of the current geometry as the user types/adjusts parameters, without running the full Build123d → STL pipeline on every change. The existing "Generate Assembly" → STL → Three.js viewer flow stays exactly as-is and remains the authoritative output.

## Prerequisite (do this first, not optional)

The coordinate math the wireframe needs (bolt positions, port positions, channel finger/trunk outlines) currently lives *inside* `_build_channels_sketch` / `_build_bolt_locations`, interleaved with actual Build123d calls. Before any frontend work:

- Extract this math into plain functions that return coordinate data (lists of points, circles, polylines) with **no Build123d objects involved** — e.g. `get_bolt_coords(params) -> List[Tuple[float,float]]`, `get_channel_layout(params) -> dict` (finger rectangles, trunk polyline points).
- These functions become the single source of truth used by both the real generator (which still builds `Sketch`/`Part` from them) and the new wireframe endpoint below.

If this extraction doesn't happen first, the wireframe will end up duplicating geometry logic in two places, and the two views will drift out of sync.

## Backend: new lightweight endpoint

- Add `/wireframe` (POST), accepting the same JSON payload shape as `/generate`.
- Instead of running `FlowCellGenerator.generate_*()`, call the new coordinate-only functions and return JSON: lists of points/circles/rectangles per part (plate outline, bolt holes, port holes, channel fingers, manifold trunk outline).
- No file I/O, no Build123d kernel calls, no session ID needed — this should return in well under 100ms.

## Frontend: rendering surface

- Use a separate **SVG or Canvas2D panel**, not the existing Three.js scene. This geometry is overwhelmingly 2D (sheet-cut layers), so a 2D renderer is simpler to build and gives a natural visual cue that this is a "preview," distinct from the real STL viewer.
- Place it either alongside the existing `#viewer` div (e.g. a toggle/tab) or as a small persistent panel in the sidebar — either works; just keep it visually distinct from the Three.js canvas so users don't confuse preview with final output.
- Draw: plate outline rectangle, bolt circles, port circles, channel finger rectangles, manifold trunk polyline — straight from the JSON, 1:1 coordinate mapping (apply a simple scale factor to fit the SVG viewport).
- Highlight: highlight or glow, preferably with an animation of the highlighted/glowing dimension, the dimensions or lines corresponding to each of the 2D digital wireframe outputs when a user hovers over the corresponding parameter that adjusts that dimension.

## Frontend: wiring to live input

- Your existing `param-form` already has one `inputs.forEach(...)` payload-collection block (used on submit). Add a second listener on the same inputs collection, on the `input` event instead of `submit`.
- Debounce it (~150ms) so it doesn't fire on every keystroke.
- POST the payload to `/wireframe`, redraw the SVG/Canvas panel on response.
- Do **not** touch the existing submit handler or `/generate` flow — this is fully additive.

## Out of scope for this pass

- No interference/collision detection yet (separate, later effort tied to the authoritative build).
- No 3D preview — flat 2D outlines are sufficient and much cheaper.
- No changes to the STL/Three.js viewer.

## Done when

- Typing in any geometry field updates the 2D preview within ~150-250ms, with no visible network lag.
- The existing "Generate Assembly" button and STL viewer behave identically to today.
- Preview and final STL agree on hole/channel positions for at least one test parameter set (sanity check that the extracted coordinate functions match what Build123d actually builds).

## Implemented Enhancements (2026-06-26)

- **3D Viewer Integration**: Instead of a separate Canvas/SVG panel, the live 2D wireframe is rendered directly into the Three.js scene using `THREE.LineSegments`. A new "Toggle All 3D Parts" checkbox allows the user to easily hide the generated STLs to inspect the wireframe.
- **Current Collector Alignment**: Fixed an issue where the wireframe for current collectors was incorrectly offset by the tab length. The wireframes are now perfectly aligned to the right-hand bounding edge (plate edge) regardless of the tab size.
- **Exploded View Integration**: The wireframe layers perfectly respect the `explode-slider` Z-axis offsets, allowing users to peel apart the 2D wireframe layers exactly like the 3D meshes.
- **Interactive Glow Highlighting**: Form inputs trigger a glowing, pulsating animation on the associated wireframe geometries (e.g. hovering `electrode_x` causes the active area rectangle to glow white).
- **Floating 2D Labels**: Each wireframe layer receives an absolute-positioned HTML `div` label that projects its 3D world coordinates to the 2D screen, keeping the parts visually identifiable. Labels gracefully fade out when the explode slider is collapsed to prevent text overlap.