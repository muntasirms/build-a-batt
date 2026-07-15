# Contributor Guide

We welcome contributions to extend the platform's capabilities! The architecture is split between a `Three.js` frontend and a `Build123d` + `FastAPI` backend.

## Extending the Backend (Geometry & Parameters)

1. **Adding Parameters**: 
   - Define the new parameter in the `CellParameters` Pydantic model located in `app/main.py`.
   - Add the new parameter as an argument to `FlowCellGenerator.__init__` in `app/generator.py`, and save it to the instance (e.g. `self.new_param = new_param`).
2. **Modifying Geometry**:
   - Locate the relevant `generate_*` method in `app/generator.py` (e.g., `generate_flow_frame()`). 
   - Use `build123d` primitives and operations. Ensure any new features scale dynamically based on the inputted parameters.
3. **Adding Manifold Patterns**:
   - Subclass `ManifoldPattern` inside `app/manifold_patterns.py`.
   - Implement the `get_fingers_layout` method returning a list of primitive shape dictionaries (rectangles, circles, polygons) for the flow distribution pattern.
   - Register the class in the `PATTERNS` dictionary at the bottom of the file.
4. **Adding Trunk Geometries**:
   - Subclass `TrunkGeometry` inside `app/manifold_patterns.py`.
   - Implement the `get_layout` method returning a list of primitive shape dictionaries for the main inlet/outlet trunks.
   - Register the class in the `TRUNK_GEOMETRIES` dictionary at the bottom of the file.

## Extending the Frontend (UI & Visualization)

1. **Adding UI Controls**:
   - Navigate to `app/static/index.html`.
   - Add the corresponding input fields in the HTML `<form id="param-form">`. Use `step`, `min`, and `max` constraints where appropriate.
   - Add an `.info-badge` tooltip for UX clarity.
2. **Updating the 2D Wireframe**:
   - To render new parameters on the 2D SVG digital twin, update `app/generator.py`'s `get_wireframe_layout` method to expose the required data.
   - Update the client-side rendering loop in `updateWireframe()` within `index.html` to consume and draw the new elements.
3. **Preset Management**:
   - If adding a parameter, ensure it is added to the `presets` object within the `applyPreset()` JavaScript function.
4. **Interaction Mapping**:
   - Update the `matchesTag()` function in `index.html` to ensure the new input field triggers the correct hover-glow animation on the 2D wireframe.
