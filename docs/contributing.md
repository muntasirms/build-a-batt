# Contributor Guide

We welcome contributions to extend the platform's capabilities! The architecture is split between a `Three.js` frontend and a `Build123d` + `FastAPI` backend.

The geometry engine is the installable `buildabatt` package (`pip install -e ".[web,dev]"`). The webapp in `app/` is a thin FastAPI layer over `buildabatt.pipeline`, so the webapp, the `buildabatt` CLI and the Python API all produce identical output. Run the tests with `pytest`.

## Extending the Backend (Geometry & Parameters)

1. **Adding Parameters**: 
   - Define the new parameter in the `CellParameters` Pydantic model located in `buildabatt/parameters.py`.
   - Add the new parameter as an argument to `FlowCellGenerator.__init__` in `buildabatt/generator.py`, and save it to the instance (e.g. `self.new_param = new_param`).
2. **Modifying Geometry**:
   - Locate the relevant `generate_*` method in `buildabatt/generator.py` (e.g., `generate_flow_frame()`). 
   - Use `build123d` primitives and operations. Ensure any new features scale dynamically based on the inputted parameters.
3. **Adding Manifold Patterns**:
   - Subclass `ManifoldPattern` inside `buildabatt/manifold_patterns.py`.
   - Implement the `get_fingers_layout` method returning a list of primitive shape dictionaries (rectangles, circles, polygons) for the flow distribution pattern.
   - Register the class in the `PATTERNS` dictionary at the bottom of the file.
4. **Adding Trunk Geometries**:
   - Subclass `TrunkGeometry` inside `buildabatt/manifold_patterns.py`.
   - Implement the `get_layout` method returning a list of primitive shape dictionaries for the main inlet/outlet trunks.
   - Register the class in the `TRUNK_GEOMETRIES` dictionary at the bottom of the file.
5. **Adding Generation Warnings**:
   - For anything that still generates but is probably not what the user intended (a fallback, an ignored setting, and later physics or manufacturability checks such as excessive pressure drop or ribs thinner than the laser kerf), call `emit_warning` from `buildabatt/diagnostics.py` anywhere in the code:
     ```python
     from buildabatt.diagnostics import emit_warning

     emit_warning(
         "rib_below_kerf",                       # stable snake_case code; never rename once released
         f"Ribs ({self.rib_thickness} mm) are thinner than the cutter kerf.",
         category="manufacturability",           # e.g. geometry | parameters | physics | manufacturability
         severity="warning",                     # "info" does not fail --strict runs
         rib_thickness=self.rib_thickness,       # extra kwargs become the warning's parameters
     )
     ```
   - The step name is filled in automatically from the enclosing `@geometry_step`. Duplicates within a run are collapsed, and warnings automatically reach the CLI output, the API responses and `generation_report.json`.
   - Raise `GeometryStepError` (or let a `@geometry_step` method raise) only when generation cannot continue.
   - Add the new code to the warnings table in `docs/scripting.md` and a case to `tests/test_library.py`.

## Extending the Frontend (UI & Visualization)

1. **Adding UI Controls**:
   - Navigate to `app/static/index.html`.
   - Add the corresponding input fields in the HTML `<form id="param-form">`. Use `step`, `min`, and `max` constraints where appropriate.
   - Add an `.info-badge` tooltip for UX clarity.
2. **Updating the 2D Wireframe**:
   - To render new parameters on the 2D SVG digital twin, update `buildabatt/generator.py`'s `get_wireframe_layout` method to expose the required data.
   - Update the client-side rendering loop in `updateWireframe()` within `index.html` to consume and draw the new elements.
3. **Preset Management**:
   - If adding a parameter, ensure it is added to the `presets` object within the `applyPreset()` JavaScript function.
4. **Interaction Mapping**:
   - Update the `matchesTag()` function in `index.html` to ensure the new input field triggers the correct hover-glow animation on the 2D wireframe.
