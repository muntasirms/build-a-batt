# Interactive Build Guide - Implementation Plan

## 1. Overview
The goal of this feature is to create an interactive assembly guide as a dedicated documentation page (`docs/build.md`) using the MkDocs Material theme. 
The guide will prompt the user to input the JSON configuration they generated from the web app. It will then query the backend to generate their custom 3D geometries, load them into a 3D viewer embedded within the documentation, and animate the step-by-step physical assembly of the battery stack.

## 2. Technical Stack
- **Framework**: MkDocs Material (via `docs/build.md`).
- **3D Viewer / Animation**: Three.js (embedded via raw HTML/JS in MkDocs). While `<model-viewer>` is excellent for static display, complex multi-part sequenced animations (like assembling a sandwich layer-by-layer) are much easier to explicitly orchestrate using a custom Three.js `AnimationMixer` or simple requestAnimationFrame loop.
- **Backend**: The existing FastAPI backend (`/generate` endpoint) will be used to generate the STLs from the provided JSON.

## 3. Step-by-Step Walkthrough UI
The layout will feature a split-pane or a sticky side-by-side design:
- **Left Side**: Scrollable text outlining the assembly steps.
- **Right Side**: A sticky 3D canvas that updates its animation loop based on the currently active step (tracked via IntersectionObserver as the user scrolls).

### Proposed Steps (from Draft)

1. **Welcome / JSON Import**: 
   - A text area to paste the `build_a_batt.json`.
   - A "Load Assembly" button that hits the backend and prepares the STLs.
   
2. **Materials & Parts Overview**:
   - **Visual**: Lays out the generated STLs side-by-side (Endplate, Gasket, Flow Frame, Current Collector, Grommet, Separator).
   - **Content**: Details on manufacturing (sheet cutting vs 3D printing) and material requirements (flexible, conductive, etc.).

3. **Hardware Preparation**:
   - **Visual**: Animation of primitive hex nuts threading onto primitive bolts (diameter based on JSON).
   - **Content**: "Screw one nut onto each bolt."

4. **Base Assembly**:
   - **Visual**: The threaded bolts slide into the base Endplate.
   - **Content**: "Insert bolts into endplate 1."

5. **Sandwiching (The Stack)**:
   - **Visual**: A looped, staggered animation stacking the components in order: Current Collector -> Grommets -> Gasket -> Flow Frame -> Gasket -> Separator -> Gasket -> Flipped Flow Frame -> Gasket -> Current Collector.
   - **Content**: Step-by-step layer tracking. Mention nickmarks.

6. **Torque Down**:
   - **Visual**: The top Endplate slides down, washers and nuts are applied, and the whole assembly compresses slightly.
   - **Content**: "Tighten bolts to specified torque."

7. **Plumbing**:
   - **Visual**: Primitive hose barbs or NPT fittings insert into the endplate ports.
   - **Content**: "Plumbing hookups - thread NPT now or use hose barbs."

8. **Leak Test**:
   - **Content**: Instructions for hydro-testing.

## 4. Execution Plan

1. **Update `mkdocs.yml`**: Add a custom JavaScript file (`docs/javascripts/build_guide.js`) and extra CSS (`docs/stylesheets/build_guide.css`) to the MkDocs config.
2. **Implement `docs/build.md`**: Create the raw HTML structure (text area, sticky canvas container, scrollable step sections).
3. **Build the Three.js Engine (`build_guide.js`)**:
   - Implement the `fetch` call to the FastAPI `/generate` endpoint.
   - Implement an STL loader to fetch the generated parts from `/download/{session_id}/...`.
   - Build a state-machine that listens to scroll events (using `IntersectionObserver` on step `<div>`s) and switches the active Three.js animation sequence.
   - Procedurally generate the bolts and nuts using Three.js `CylinderGeometry` since those aren't exported by the backend currently.
4. **Refine Animations**: Tweak offsets, timings, and camera angles for each step to ensure clarity.
5. **CORS / API routing**: Ensure MkDocs (often served on port 8000/8080) can successfully make API requests to the FastAPI backend without CORS errors (or mount MkDocs inside FastAPI).
