# Manifold Patterns Architecture

The Flow Battery design platform uses a modular, Strategy Pattern-based architecture to define and generate the flow distribution manifolds. This allows developers to easily add new flow channel geometries without modifying the core `FlowCellGenerator` CAD logic.

## Core Concepts

The system separates the **mathematical coordinate layout** of the manifolds from the **Build123d CAD generation**. By returning pure Python dictionaries of shapes and coordinates, the same pattern logic can be used to simultaneously:
1. **Drive the high-fidelity 3D CAD kernel** for STL generation.
2. **Drive the lightweight 2D Three.js wireframe** for real-time frontend previews.

### `ManifoldPattern` Base Class
Located in `buildabatt/manifold_patterns.py`, this abstract base class defines the interface that all specific manifold patterns must implement. 

**Required Overrides:**
- `get_name()`: Returns the string identifier for the pattern (e.g., `'straight'`).
- `get_fingers_layout(...)`: Returns a list of dictionary representations of the distribution fingers mapping the active area to the main manifold trunk.
- `get_trunk_layout(...)`: Returns a list of dictionary representations of the primary manifold trunk connecting the fluid port to the distribution fingers.
- `validate(**kwargs)`: (Optional) Allows the pattern to raise `ValueError`s if the provided UI parameters are mathematically impossible.

**Provided Infrastructure:**
- `build_fingers(...)` & `build_trunk(...)`: These methods are called directly by the `FlowCellGenerator`. They internally call their respective `_layout` function and then pass the resulting dictionary to `_render_layout()`.
- `_render_layout(layout)`: A universal rendering engine that recursively parses the coordinate dictionaries and natively translates them into `Build123d` `Rectangle`, `Circle`, and `Polygon` sketches.

## Layout Dictionary Schema

The layout generators return a list of primitive shapes. The supported shape formats are:

- **Rectangle**: `{'type': 'rectangle', 'cx': float, 'cy': float, 'w': float, 'h': float}`
- **Circle**: `{'type': 'circle', 'cx': float, 'cy': float, 'r': float}`
- **Polygon**: `{'type': 'polygon', 'points': [(x, y), (x, y), ...]}`
- **Clipped Group**: `{'type': 'clip_rect', 'cx': float, 'cy': float, 'w': float, 'h': float, 'shapes': List[dict]}`
  - Used for bounding and clipping complex unit-cell arrays so they neatly terminate at the manifold boundaries.

## Implemented Strategies

### Active Strategies
1. **`StraightFingerPattern`**
   - **ID:** `'straight'`
   - **Description:** Traditional straight rectangular channels connecting the trunk to the active area. Spacing and width are determined by the selected distribution growth pattern (arithmetic, geometric, etc.).

2. **`TiledUnitCellPattern`** (Inherits from `StraightFingerPattern`)
   - **ID:** `'tiled'`
   - **Description:** Replaces the standard fingers with a grid of repeating geometric unit cells (e.g., diamonds, circles, droplets) mathematically cropped to the distribution zone. Relies on `tiled_shape`, `tiled_width`, `tiled_height`, and `tiled_overlap`.

### Deprecated Strategies (Backend Only - Not in Use in Current Version)
3. **`SerpentineFingerPattern`** [DEPRECATED] (Inherits from `StraightFingerPattern`)
   - **ID:** `'serpentine'`
   - **Status:** Deprecated. Removed from the frontend UI options in the current version; backend generation code retained for backward compatibility with legacy saved configs.
   - **Note:** Do not confuse with `SerpentineTrunk` (the trunk geometry), which remains active and fully supported.

4. **`HierarchicalBranchingPattern`** [DEPRECATED] (Inherits from `ManifoldPattern`)
   - **ID:** `'hierarchical_branching'`
   - **Status:** Deprecated. Removed from the frontend UI options in the current version; backend generation code retained for backward compatibility with legacy saved configs.

## How to Add a New Pattern

1. **Create the Class:** Subclass `ManifoldPattern` in `buildabatt/manifold_patterns.py`.
2. **Implement Logic:** Write the mathematical generation logic in `get_fingers_layout` and `get_trunk_layout`. Return lists of valid shape dictionaries.
3. **Validate Params:** Override `validate()` if your pattern requires specific constraints (e.g., overlap cannot exceed unit height).
4. **Register:** Add your class to the `PATTERNS` dictionary at the bottom of the file (`PATTERNS = {p.get_name(): p for p in [StraightFingerPattern, ...]}`).
5. **Update UI:** Add your pattern's name to the `<select id="manifold_type">` dropdown in `app/static/index.html` and add any necessary input sliders for its specific parameters.
