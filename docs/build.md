# Fabrication & assembly

The interactive build guide now lives in the designer. Generate your design, then
open **Build** in the top bar: it steps through your exact parts in 3D, layer by
layer, with the bolt length and part sizes worked out for your stack.

[Open the build guide in the designer](/?stage=build){ .md-button .md-button--primary }

This page collects the reference material behind those steps.

## Materials

Every part must be compatible with your electrolyte. Check chemical compatibility
before you cut anything.

| Part | What it needs to do | Typical materials |
|---|---|---|
| Gaskets | Seal the stack. Flexible and compressible, around Shore 70A to 90A. | EPDM, Viton, printed TPU or foaming TPU |
| Current collectors | Conduct current without corroding. | Graphite plate or composite; or copper or aluminium plate laminated with graphite foil on both sides |
| Grommets | Keep electrolyte off the edges of the collector ports. Inert, slightly thicker than the collector. | EPDM, Viton, PP, PE, TPU |
| Separators | Depend on the chemistry. | Size-exclusion separators or ion-exchange membranes; FCDI uses one anion and one cation exchange membrane per middle chamber |
| Flow frames | Hold the electrode and carry the flow channels. | Any sheet that survives the electrolyte; 3D print if the channels have a floor |
| End plates | Stay flat under clamping load. | 10–20 mm aluminium or 15–25 mm acrylic |
| Electrodes | Sit in the flow frame windows. | Graphite felt cut to the window size |

Everything can be cut from sheet except the flow frames when the channels have a
floor (`manifold_wall_thickness` above 0) and the end plates when they have
integrated hose barbs. Laminated collectors risk delamination or pinholes in
service; folding the foil into the grommet holes helps.

## Stacking order

Bottom to top, for one battery cell:

1. End plate, with the bolts pushed up through it
2. Current collector, then a grommet in each port hole
3. Gasket
4. Anode flow frame with its electrode
5. Gasket
6. Separator
7. Gasket
8. Cathode flow frame with its electrode: the same part as the anode frame, flipped over
9. Gasket
10. Top current collector (flipped), grommets, then the top end plate

For more cells, a bipolar plate (with its own grommets) and a gasket go between the
cathode frame of one cell and the anode frame of the next. Cells are electrically in
series and hydraulically in parallel.

3-stream FCDI cells replace the separator with an anion exchange membrane, the middle
flow frame and a cation exchange membrane, each separated by gaskets. 4-stream cells
repeat concentrate and diluate chamber pairs; the diluate frame is mirrored left to
right so it reaches the other pair of side ports.

## Tips

- **Thin membranes** (under about 25 µm) are easier to handle wet. Wet them with
  electrolyte and press the edges flat against the gasket below.
- **Flipping the cathode frame** is what keeps the two electrolytes apart: its
  channels join the other diagonal pair of ports.
- **Clamping:** tighten a little at a time in a criss-cross (star) pattern so the
  gaskets compress evenly. Overtightening can crack plates or push gaskets into the
  channels.

## Plumbing and leak test

Each electrolyte enters and leaves on opposite corners. With hose barbs, push the
tubing on. Without them, tap the ports for your fittings (size
[the port diameter](parameters.md#liquid_port_diameter) to the tap drill). Each
stream has two ports at each end of the stack, so either feed both or plug the
ones you do not use. In FCDI cells, the side ports carry the middle streams.

Before you use real electrolyte, run water through every stream and check for leaks,
both out of the stack and between streams.

Guides for plumbing, chemistry choice and operation are in progress.
