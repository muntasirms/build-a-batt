# Frontend overhaul

Status: implemented 2026-11-24. Differences from the plan below: the stepper has three
stages (Design, Generate, Build), with the live check shown as a status dot on Design;
the old opt-in tutorial was dropped in favour of the welcome page, inline help and recipes.

Known follow-ups:
- `bill_of_materials()` counts 5n+1 gaskets for a battery stack; the assembly sequence
  (`app/static/js/assembly.js`, same order as the old viewer and build guide) uses 4n,
  and the battery BOM omits bipolar plates and grommets. One of the two needs correcting.
- `check()` accepts an electrode window that runs into the ports or bolt holes
  (for example `electrode_y` 195 on a 200 mm plate), so the designer cannot flag it.
- ~~`webapp_demo.gif` shows the old UI~~: replaced by `webapp_scale.gif`, `webapp_hardware.gif` and `webapp_build.gif` (`readme_assets/scripts/capture_webapp_gif.py`).

## Why

The webapp is a single 2,141-line `app/static/index.html`. A new visitor lands on an
empty viewer next to a closed form of ~45 fields, with no statement of what the tool
makes. Errors arrive as `alert()` dialogs, the structured warnings the API returns are
never shown, and the app never links to the docs. The build guide lives in MkDocs with
its own three.js viewer, asks for the JSON to be pasted in, and regenerates the whole stack.

Nobody depends on the current UI yet, so this is a rewrite of the frontend, not a patch.
The backend (`buildabatt`, the FastAPI routes, the JSON format) stays the same.

## What stays

- Parameters on the left, viewer on the right.
- The live wireframe check before the slow 3D generate step.
- Hovering or focusing a field lights up the matching geometry.
- The tooltip text: it moves into one data file and is reused by the docs.
- One JSON file per design.

## The flow

```
Welcome ──► Design ──► Generate ──► Build
 (first     (form +     (3D solids,   (step-by-step
  visit)     live check)  downloads)    assembly guide)
```

One header holds the brand, the design name, a four-stage stepper and the tools
(Recipes, JSON, Copy link, Docs). Below it there are two regions: a **stage panel**
(about 400 px) and the **viewer**. The panel's content changes with the stage; the
viewer stays put.

| Stage | Panel | Viewer |
|---|---|---|
| Welcome | hidden; the welcome page fills the main area | — |
| Design | architecture switch, spec strip, Essentials, collapsed advanced groups, sticky Generate | Plan (SVG top view of one layer) or Stack (3D wireframe layers); diagnostics panel underneath |
| Generate | summary, Download all, file list, parts toggles, "Next: build it" | Stack with solid parts and explode |
| Build | step list (materials, hardware, every layer, grommets, torque, leak test) | Stack animates to the current step |

The Generate and Build stages unlock after the first generation. Editing a field
afterwards marks the results as out of date and offers to regenerate.

### Welcome
- Two sentences on what the tool makes; four steps from start to assembly.
- Three reactor types (2-, 3- and 4-stream) with renders.
- Five preset cards showing plate size, active area, stream count and intended use.
- Import JSON, and links to the docs.
- Shown on the first visit. Later visits reopen the last design (localStorage). The logo
  or "New design" brings the welcome page back.

### Design
- The form is **built from a schema**. Nothing is hand-written per field.
- Essentials: plate size, electrode window, electrode gap, cells, port diameter, bolts
  (plus middle gap and chamber pairs for FCDI).
- Advanced groups are collapsed and show "N changed".
- Each field has a unit inside the input, an info button that opens help inline (works
  with keyboard and touch) and a "More in docs" link to `/docs/parameters/#<key>`.
- Invalid input is flagged on the field itself. The viewer keeps the last valid geometry
  and says so. No modals.
- The diagnostics panel lists API errors and warnings (severity, message, code). Each
  item has a "Go to field" button when the warning names a parameter.

### Recipes
- A drawer of goals: scale up, match my hardware, lower pressure drop, lower resistance,
  more cells, desalination, clamp a large cell.
- Each recipe lists the fields to change with the current value → suggested value, the
  reason, and the trade-off. "Apply" is one undoable step.

### Build (replaces the MkDocs build guide)
- Uses the meshes that are already loaded. No second generation, no pasting.
- Steps come from the same assembly sequence the viewer uses, so they cannot drift apart.
- Next and Back buttons or the arrow keys step through; the stack animates to show the
  current layer.

## Single sources of truth

| Data | File | Used by |
|---|---|---|
| Parameter labels, units, groups, help, visibility rules, highlight tags | `buildabatt/data/parameter_info.json` | `/api/schema` → form; MkDocs hook → parameter reference |
| Presets | `buildabatt/data/presets/*.json` | `/api/presets` → welcome and preset menu |
| Recipes | `buildabatt/data/recipes.json` | `/api/recipes` → recipes drawer; MkDocs hook → recipes page |
| Assembly sequence | `app/static/js/assembly.js` | stack viewer, parts list, build guide |

Tests check that every `CellParameters` field has an entry in `parameter_info.json`,
that every preset passes `check()` with no warnings, and that recipes only name real fields.

## Links between the app and the docs

| From | To | URL |
|---|---|---|
| App field help | Parameter reference | `/docs/parameters/#electrode_gap` |
| App header | Docs home | `/docs/` |
| Docs nav and pages | Designer | `/` |
| Parameter reference entry | Designer with that field focused | `/?focus=electrode_gap` |
| Recipes page | Designer with recipe open | `/?recipe=lower-pressure-drop` |
| Build docs page | In-app build guide | `/?stage=build` |
| "Copy link" | Same design anywhere | `/#design=<base64url JSON>` |

The design travels in the URL fragment, so it never reaches the server.

## Technical choices

- **No build step.** Plain ES modules plus an import map for three.js
  (`three@0.170.0` from jsDelivr). There is no Node toolchain in the dev environment or
  in the Docker image, and a Python-first project should not need one to change a
  label. The Dockerfile does not change.
- **Plan view is SVG**, drawn from the `/wireframe` layout in millimetres. It gives sharp
  lines and dimension labels, and highlighting is a CSS class. **Stack view is three.js.**
- **State:** a small store (values, loaded preset, change tracking, undo) that autosaves
  to localStorage. URL parameters and the fragment take priority on load.
- Wireframe checks are debounced at 250 ms and the previous request is aborted.
  Nothing is sent while a field doesn't parse as a number.
- Styling: CSS custom properties, Inter and JetBrains Mono, a graphite dark theme, the
  existing green accent, and the four stream colours from the README renders
  (anolyte blue, catholyte orange, diluate green, concentrate teal).
- Below 900 px the panel stacks under the viewer.

## Files

```
app/static/
  index.html            app shell + import map
  css/app.css
  img/                  welcome renders (crops of readme_assets/images)
  js/main.js            boot, routing between stages, deep links
  js/store.js           design state, persistence, undo
  js/api.js             fetch wrappers, error normalisation
  js/dom.js             tiny element helper
  js/form.js            schema-driven parameter panel
  js/plan.js            SVG plan view
  js/stack.js           three.js stack view (wireframes + solids)
  js/assembly.js        assembly sequence
  js/diagnostics.js
  js/welcome.js
  js/recipes.js
  js/results.js
  js/build.js
app/main.py             + /api/schema, /api/presets, /api/recipes
buildabatt/data/        parameter_info.json, presets/, recipes.json
buildabatt/parameter_info.py   loaders
docs/hooks/reference.py        renders the parameter reference and recipes pages
docs/parameters.md, docs/recipes.md   new pages
docs/build.md           rewritten as fabrication reference + link into the app
```

Removed: `app/static/tutorial.js`, `app/static/tutorial.css`,
`docs/javascripts/build_guide_v2.js`, `docs/stylesheets/build_guide.css`.
The existing `/wireframe`, `/generate`, `/download*` routes stay as they are.

## Out of scope for now
- Live performance estimates (pressure drop, power).
- A light theme.
