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