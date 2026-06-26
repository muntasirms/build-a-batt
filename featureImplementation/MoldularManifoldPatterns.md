# Memo: Implementing Modular Manifold Patterns

**To:** Implementation Team
**From:** Design/Architecture
**Date:** 2026-06-25
**Re:** Refactoring `_build_channels_sketch` into swappable pattern strategies (serpentine, branched, etc.)

---

## Goal

Make the channel/manifold shape swappable (straight fingers today, serpentine/branched/other later) without touching the rest of `FlowCellGenerator`, and without ever requiring an end user to write Build123d code. New patterns are added by writing one new strategy class.

## Prerequisite (do this first, not optional)

`_build_channels_sketch` currently bundles three separable concerns into one method. Split them before adding any new pattern:

1. **Gap-spacing strategy** — already exists as `_layout_rectangles`'s `growth` modes (exp/arith/power). Keep as-is, just extract as its own callable.
2. **Finger shape strategy** — currently always `Rectangle(width, finger_h)`. This is the thing serpentine/branched patterns actually replace.
3. **Trunk shape strategy** — currently always a tapered trapezoid with port tangent-lines. Usually unchanged by finger-shape choice, but should be swappable independently in principle.

Define a minimal interface (informal Python `Protocol` is fine, no need for a heavy framework):

```python
class ManifoldPattern:
    def build_fingers(self, gap_positions, gap_widths, finger_height, side) -> Sketch: ...
    def build_trunk(self, port_coords, aa_bounds, manifold_min_width, manifold_max_width) -> Sketch: ...
```

Extract today's behavior as `StraightFingerPattern` — must produce byte-for-byte identical geometry to today's output. This is a refactor, not a behavior change; verify with a diff/comparison test before moving on.

## Connection Requirements (critical — read before writing a new pattern)

Any new pattern, regardless of internal shape, **must** satisfy these or it will produce broken or non-manufacturable geometry:

1. **Finger-to-port-trunk connection**: fingers must terminate exactly at the trunk boundary (`dist_inlet_y` / `dist_outlet_y` in current code) with no gap or overlap. If a serpentine finger winds, its net start/end points — not its midpoint geometry — are what must align to the trunk boundary.
2. **Finger-to-electrode connection**: the electrode-facing end of every finger must align with the active-area boundary (`aa_y_min` / `aa_y_max`). This is what actually delivers electrolyte to the electrode — any pattern that doesn't terminate flush here breaks flow delivery, regardless of how it looks in between.
3. **Trunk-to-port tangency**: the trunk's connection to the circular port (`_get_tangent_points` logic) assumes a simple polygon trunk. If a new pattern changes trunk shape (not just finger shape), the tangent-line math must be re-derived for that shape — don't reuse `_get_tangent_points` blindly against a non-trapezoidal trunk without checking it still produces a valid, non-self-intersecting boundary.
4. **Total width conservation**: whatever the finger pattern does internally, the sum of finger widths + rib widths across the row must still equal `electrode_x` (or `electrode_y` for the perpendicular case). This is currently enforced implicitly by `_layout_rectangles`; a new pattern must preserve this invariant explicitly if it doesn't reuse that function directly.
5. **Validity check ownership**: each pattern must implement its own validity check (e.g. serpentine: minimum bend radius vs. available width within `dist_len`; branched: branch widths must sum sensibly at each split). Don't assume the existing `min_first_gap` check from `_layout_rectangles` covers new pattern types — it doesn't, by design.

## Suggested Implementation Order

1. `StraightFingerPattern` (extraction only, verify it's identical to current output)
2. `SerpentineFingerPattern` — parametrize by amplitude, bend count, bend radius; lowest geometric risk since trunk shape is unchanged, only the finger path
3. `TiledUnitCellPattern` — takes a small declared unit-cell shape (width, length, repeat count) and repeats it along the gap layout; this is the path to "custom-feeling" patterns without free-form import
4. `BranchedDistributionPattern` — defer until 2 and 3 are working; requires new trunk-shape handling per Connection Requirement #3, genuinely harder

## User-Facing Exposure

Pattern choice is a **named dropdown** in the UI (today's `distribution_pattern` select becomes the pattern selector, extended with new named options as they're implemented) — never raw class names or code. Each pattern's own tunable parameters (e.g. serpentine amplitude) appear as additional form fields only when that pattern is selected, same conditional-subform pattern already used for `use_hose_barbs`.

## Out of Scope for This Pass

- Reynolds-number/flow-criteria-driven pattern generation (needs a deliberate link to the simulation layer — separate effort)
- Custom SVG/DXF import (different validation problem entirely — descoped, see prior discussion)

## Done when

- `StraightFingerPattern` reproduces current output exactly.
- At least one new pattern (recommend serpentine) is selectable from the UI, generates valid connected geometry satisfying all five Connection Requirements above, and fails its own validity check gracefully (clear error, not a malformed part) when parameters make it infeasible.