# Memo: Implementing Hierarchical Branching Manifold Patterns

**To:** Implementation Team
**From:** Design/Architecture
**Date:** 2026-06-25
**Re:** Adding a recursive/branching tree manifold pattern, in Build123d generation and the live 2D wireframe twin

---

## Goal

Add a new manifold pattern — a hierarchical, recursively branching distribution tree (mimicking industrial bifurcating manifolds) — that fits the existing `ManifoldPattern` architecture (`app/manifold_patterns.py`) and is automatically available to both the Build123d CAD pipeline and the live 2D wireframe twin, with no duplicated geometry logic between them.

This is a bigger departure than prior patterns: it doesn't cleanly subclass `StraightFingerPattern`, because the trunk and fingers conceptually merge into one recursive structure. Treat it as a new direct subclass of `ManifoldPattern`.

---

## Part 1: Mathematical Structure (shared by both consumers)

Implement this as pure-Python coordinate generation — no Build123d calls, no Three.js calls. This is what makes it reusable by both backend and frontend without duplication.

### Core recursive function

```python
def generate_branch(origin, direction, length, width, depth_remaining, span, params):
    """Returns a flat list of polygon dicts: the current segment plus all descendants."""
    segment = make_segment_polygon(origin, direction, length, width)  # tapered or rectangular quad

    if depth_remaining == 0 or (span / params.branching_factor) < params.min_final_gap:
        return [segment]  # leaf node — this is the "finger" that reaches the electrode boundary

    children = []
    child_span = span / params.branching_factor
    child_width = width_rule(width, params.branching_factor, params.width_rule)
    branch_point = origin + direction * length * params.branch_position_ratio
    for angle_offset in symmetric_angles(params.branching_factor, params.branch_angle):
        child_direction = rotate(direction, angle_offset)
        children += generate_branch(branch_point, child_direction, remaining_length(...),
                                      child_width, depth_remaining - 1, child_span, params)
    return [segment] + children
```

### Required parameters

- `branching_factor` (int, ≥2): children per junction
- `max_depth` (int, ≥1): generation cap — hard ceiling, recommend ≤5 regardless of UI input, independent of the geometric stop condition below
- `min_final_gap` (float, mm): **this is both the manufacturability constraint and the recursion-termination condition** — recursion stops at whichever generation would produce a lateral spacing below this value, even if `max_depth` hasn't been reached
- `width_rule` (enum: `area_preserving` | `flow_preserving` | `constant`): how child width is derived from parent width at each split. Default to `area_preserving` (`w_child = w_parent / sqrt(branching_factor)`) — this is the physically-motivated default; `flow_preserving` (`w_child = w_parent / branching_factor`) is more conservative on pressure drop; expose as a named choice, don't hardcode
- `branch_angle` (float, degrees): divergence angle per child, symmetric around parent heading
- `branch_position_ratio` (float, 0-1): where along the parent segment's length the next split occurs
- `root_mode` (enum: `point` | `segment`): `point` = single origin at the port, tree fans out to cover the full electrode-facing span; `segment` = today's trunk-style root, branch origins distributed along a line, each sprouting its own (typically shallower) sub-tree. **Implement `point` and `segment` as the same recursive function with a different initial call**, not as two separate code paths.

### Validation (implement in `validate()`, before generation)

- `branching_factor >= 2`, `max_depth >= 1`
- At least one full generation must fit before `min_final_gap` is violated — reject configurations where the very first split already violates it
- **Overlap check**: compute each leaf's final lateral envelope (position ± half-width) and confirm no two leaves overlap. With wide `branch_angle` and multiple generations, sibling subtrees can overlap well before it's visually obvious — this must be checked analytically, not discovered as a broken boolean later
- Confirm the tree's total lateral extent stays within `aa_bounds` (doesn't branch outside the electrode width/manifold zone)

---

## Part 2: Backend (Build123d) Implementation

1. Subclass `ManifoldPattern` directly (not `StraightFingerPattern`) as `HierarchicalBranchingPattern` in `app/manifold_patterns.py`.
2. `get_fingers_layout(...)`: call `generate_branch(...)` once per origin (one call if `root_mode='point'`, one call per trunk-distributed origin if `root_mode='segment'`), flatten results, return as a list of `{'type': 'polygon', 'points': [...]}` dicts — this matches the existing schema exactly, no new shape type needed.
3. `get_trunk_layout(...)`:
   - `root_mode='segment'`: keep today's trapezoid logic, sized to feed the branch origin points.
   - `root_mode='point'`: return an empty list (or a minimal port-tangent stub) — the recursive tree's first generation *is* the trunk in this mode. Don't try to force a separate trunk shape here.
4. Geometry build: every leaf and internal segment is already a polygon, so build one `BuildSketch` containing all of them (`with BuildLine(): Polyline(points); make_face()` per segment, same pattern as the existing inlet/outlet manifold blocks) — Build123d unions sketches within one context automatically. This slots into the existing channel-sketch → extrude pipeline in `generate_flow_frame`/`generate_flow_field` with no new build step type.
5. **Junction geometry**: start with sharp polygon vertices at splits (cheap). Only add fillets at junctions if you actually hit `make_face()` robustness failures at extreme branch angles — don't pre-optimize this.
6. Register in the `PATTERNS` dict at the bottom of `manifold_patterns.py`, same as existing patterns.

---

## Part 3: Frontend (Live 2D Wireframe Twin) Implementation

This should require **zero new rendering code** if the wireframe twin was built per the earlier wireframe memo (consuming the same dictionary schema via `_render_layout`-equivalent logic). Confirm before implementing:

1. The `/wireframe` endpoint calls the same `get_fingers_layout`/`get_trunk_layout` methods as the CAD path — since `HierarchicalBranchingPattern` returns standard `{'type': 'polygon', ...}` dicts, the existing 2D renderer (SVG/Canvas, per the wireframe memo) draws it identically to any other pattern's output, with no pattern-specific frontend code.
2. Add `'hierarchical_branching'` as a new `<option>` in the `<select id="manifold_type">` dropdown.
3. Add new form fields for this pattern's specific parameters (`branching_factor`, `max_depth`, `min_final_gap`, `branch_angle`, `branch_position_ratio`, `width_rule` dropdown, `root_mode` dropdown), shown only when this pattern is selected — same conditional-subform pattern already used for hose barbs and other pattern-specific fields.
4. Debounced live updates already wired (per wireframe memo) will redraw the tree as parameters change with no additional plumbing.

If the existing frontend renderer makes any pattern-specific assumptions (e.g. assumes fingers are always straight rectangles, not arbitrary polygons), fix that assumption now — it will also block `SerpentineFingerPattern`/`TiledUnitCellPattern` from rendering correctly and should already be generic per the dictionary schema design.

---

## Out of Scope for This Pass

- Junction fillets/blending (only if forced to by `make_face()` failures)
- Asymmetric branching factor per depth level (treat `branching_factor` as constant across generations for v1)
- Flow-rate-based automatic width optimization (this is a fixed geometric rule, not simulation-driven — that's the separate Re-driven patterning effort, already descoped)

## Done When

- `HierarchicalBranchingPattern` is selectable from the UI in both `point` and `segment` root modes
- `validate()` correctly rejects configurations that would self-intersect or violate `min_final_gap` on the first generation, with a clear error message
- The live 2D wireframe renders the tree identically in shape to the final Build123d output for at least one test parameter set
- A generated STL/DXF with this pattern opens cleanly with no malformed faces at default parameter values