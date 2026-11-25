# Using the designer

The [designer](/) turns one set of parameters into a complete, manufacturable cell
stack. It works in three stages, shown in the top bar: **Design**, **Generate** and
**Build**.

[Open the designer](/){ .md-button .md-button--primary }

## 1. Pick a starting point

The first time you open the designer it shows the starting points:

- **A reactor type:** a 2-stream redox flow battery, a 3-stream flow capacitive
  deionization (FCDI) or electrodialysis cell with a middle chamber, or a 4-stream
  FCDI cell with concentrate and diluate chamber pairs.
- **A proven cell:** presets such as the MIT Gen2 lab cell or the FBRC large format
  cell, with their plate size and electrode area shown.
- **Your own file:** import a `build_parameters.json`. Every download includes one.

Your design is saved in the browser as you work. The next time you open the designer
it picks up where you left off; the logo takes you back to the starting points.

## 2. Design

The left panel holds the parameters. **Essentials** are the handful that set most
of the design: plate size, electrode window, electrode gap, number of cells, port
diameter and bolts. Everything else is in collapsed groups, each showing how many
fields you have changed.

- Press **i** next to a field for an explanation, with a link to its entry in the
  [parameter reference](parameters.md).
- Hovering over or editing a field lights up the matching geometry in the viewer.
- The **Plan** view draws one layer from above (flow frame, gasket, current collector
  or end plate). **3D stack** shows every layer.
- **Recipes** in the top bar suggests changes for common goals, such as lower
  pressure drop or scaling up, worked out against your current design. See
  [Design recipes](recipes.md).

The geometry is checked as you type. Problems appear in **Diagnostics** under the
viewer, each linked to the field it concerns; nothing pops up while you type. If a
value breaks the geometry, the viewer keeps showing the last valid version and the
field offers to revert.

## 3. Generate

**Generate assembly** builds every part with the CAD kernel. You then get:

- **3D files:** STEP and STL, for printing, CNC and CFD meshing.
- **2D files:** DXF of every flat part, for laser, waterjet or die cutting.
- **Fluid domains:** the wetted volume of each stream, ready to mesh.
- **BOM.txt**, **build_parameters.json** and **generation_report.json** (with any
  warnings).

Toggle part types in the panel to look inside the stack, and use **Explode** to
spread the layers apart.

## 4. Build

**Build** walks through assembly one layer at a time, using the parts you just
generated: materials, bolts, every layer, grommets, clamping and a leak test. Use
**Next** and **Back** or the arrow keys. See
[Fabrication & assembly](build.md) for the reference material.

## Sharing a design

- **Copy link** puts the whole design in a link. The design is stored in the part of
  the URL after `#`, so it is never sent to the server.
- **JSON** shows the design as `build_parameters.json`. Copy it, download it, or paste
  another design to import it. Older parameter names still load.

Links into the designer that the docs use:

| Link | Opens |
|---|---|
| `/?preset=fbrc-large-format` | The designer with a preset loaded |
| `/?focus=electrode_gap` | The designer with that field selected and its help open |
| `/?recipe=lower-pressure-drop` | The recipes drawer at that recipe |
| `/?stage=build` | The build guide for your current design |
