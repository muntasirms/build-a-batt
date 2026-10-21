# How to Use the Platform

Build a Batt provides a deeply parameterized CAD engine accessible via an interactive web interface. Instead of downloading static CAD models, you can dynamically generate an entire battery stack or multi-stream flow cell assembly on the fly. 

## 1. Adjust to Your Constraints
You can fine-tune every parameter to match the hardware, threading standards, and raw materials you actually have lying around:
- **Cell Architecture**: Choose between standard 2-stream Redox Flow Battery (RFB), 3-stream Flow Capacitive Deionization / Electrodialysis (with middle desalination chamber), or 4-stream FCDI (with repeating concentrate and diluate chamber pairs).
- **Plate & Cell Dimensions**: Total plate footprint, electrode active area, flow plate thickness, and middle frame thickness.
- **Plumbing Port Sizing & Layout**: Fluid port diameters, inset ratios, and automatic orthogonal port placement for multi-electrolyte streams.
- **Bolt Clearances & Hardware**: Perimeter tie-rod hole counts, diameters, and current collector tabs.
- **Manifold & Distribution Parameters**:
  - Independent manifold configurations for primary electrode streams (Streams 1 & 2), middle concentrate stream (Stream 3), and diluent stream (Stream 4).
  - Tapered trapezoidal or serpentine trunk channels with math-based finger distribution (Exponential, Arithmetic, Power).
  - Optional "Mirror Concentrate Settings" toggle for rapid 4-stream cell configuration.

## 2. Real-Time Visualization
The platform provides instant 2D digital twin wireframes with live parameter hover highlighting. You can verify geometries, overlap constraints, and flow-field layouts instantly before committing to a lengthy 3D generation step. The exploded 3D view lets you inspect internal chamber sequences and grommet sealing interfaces.

## 3. Export Capabilities
You can export individual parts as:
- **3D Files**: STL, STEP (for visualization, 3D printing, and CFD fluid domain meshing).
- **2D Vector Files**: SVG, DXF (for laser cutting, waterjet, and rolling die cutting).
- **Interactive BOM & Assembly Guide**: Dynamic bill of materials and step-by-step assembly instructions generated specifically for your chosen cell architecture and cell count.
