# Build a Batt - Tutorial Walkthrough Feature

## Overview
This document outlines the design and technical implementation plan for an interactive onboarding/walkthrough tutorial for the Build a Batt web application. The tutorial will guide users through the process of generating design files, explaining the parameterized model variables, and highlighting key sections of the interface.

## User Experience (UX) & Design
The tutorial will follow the aesthetic of the main web application (dark theme, `--bg-main: #1e1e1e`, green accents `--accent-green: #23B14D`). 

### Key Features
- **Progressive Highlighting:** Dims the background and highlights the specific UI element for each step.
- **Auto-adjustment:** Programmatically updates values (e.g., changing a dimension or selecting a preset) during specific steps to demonstrate live updates.
- **Interactive Highlighting:** Selecting an input field will make the corresponding 3D component "glow" in the viewer.
- **Easy Exit:** Users can exit at any time by pressing `ESC`, clicking an `[X]` button, or clicking outside the highlighted area.

### Step-by-Step Flow

1. **Welcome Modal (Center Screen)**
   - **Content:** "Welcome to Build a Batt, a flow battery prototyping platform that allows you to generate and share design files for flow batteries of any size, hook up to any bolt, or connect to any plumbing - from research prototypes, to large scale reactor cells. On this page, you'll be able to choose the design properties of your cell, do some QA to make sure the cell is a valid geometry, get some first-pass performance estimates, and then generate your design files to fabricate the cell."
   
2. **Presets (Highlight: `.preset-btn` container)**
   - **Content:** "At the top, you can select from three different cell geometries that replicate the dimensions of other open hardware flow cells - the MIT Gen2 is a popular research-scale prototype, the FBRC large format is a medium-size cell for pilot testing, and Big Stack is a placeholder example of a large stack."
   - **Action:** Auto-click "MIT Gen2" to show the update.

3. **Customization - Plate Dimensions (Highlight: `Plate Dimensions & Area` details)**
   - **Content:** "For more customization, on the left, you'll find parameters organized by category. Plate dimensions dictate the footprint of the cell, the superficial surface area of the current collector, reactive surface area, and electrode thickness."
   - **Action:** Auto-expand the details section.

4. **Customization - Manifolds (Highlight: `Manifolds & Channels` details)**
   - **Content:** "Manifolds and channels settings allow you to change how the flow distributes from the inlet of the flow frame through the width of the electrode area - ideally allowing for even flow of liquid across the electrode area."

5. **Customization - Hardware & Ports (Highlight: `Hardware & Ports` details)**
   - **Content:** "This section defines how your cell stack interfaces with the rest of your system - from current collector tabs and leads, to bolt hole sizes, and plumbing hookups (like threaded holes or hose-barbs)."

6. **Interactive Exploration (Highlight: Sidebar parameters)**
   - **Content:** "Explore and fiddle with the different parameters! When selecting or editing a variable, the corresponding part of the model will glow. Knowing your target power output and hardware dimensions will help. (Note: A guide for plumbing and a live power output estimate calculator will be available here soon!)."

7. **Live Wireframe (Highlight: `#viewer`)**
   - **Content:** "As you update a parameter, a wireframe outline will live-update. This allows you to check if geometries are broken or channels intersect with each other."

8. **Explode View (Highlight: Z-Axis Explode Slider/Control)**
   - **Content:** "You can look at individual parts and explode the z-axis to look at the cell's internal components."
   - **Action:** Auto-trigger the explode animation slightly to demonstrate.

9. **Generate Assembly (Highlight: `Generate 3D Models` button)**
   - **Content:** "Once you're ready to look at the 3D rendering, hit 'Generate Assembly', which will generate your 3D design files and display them in the model viewer."

10. **Export & Share (Highlight: `#export-json-btn`)**
    - **Content:** "Hit 'Export & Copy' at the top to copy the settings for your specific build. You can share this JSON with others to reproduce your exact cell, or document it for your own records."

11. **Download Files (Highlight: Download container at bottom)**
    - **Content:** "Once you're happy with your design, scroll to the bottom to download your files, and proceed to our build page for a guide on fabricating and assembling your cell!"

---

## Technical Implementation Plan

### Frontend (Vanilla JS + CSS)

We will implement a custom, lightweight Vanilla JS tutorial overlay system rather than introducing heavy third-party dependencies. This ensures it perfectly matches the app's dark theme and provides the exact flexibility required (like triggering Three.js highlighting).

#### 1. Core Tutorial Engine (`tutorial.js`)
- **State Management:** Track the current step index.
- **Overlay & Masking:** Create a `<div id="tutorial-overlay">` with `box-shadow` or `mix-blend-mode` to dim the background while keeping the target element highlighted (using `getBoundingClientRect()`).
- **Tooltip Modal:** A floating `<div id="tutorial-tooltip">` positioned relative to the highlighted element. It will contain the text, a "Next" button, a "Prev" button, a step counter, and an "X" close button.
- **Event Listeners:** 
  - `keydown` for `Escape` to close.
  - `click` on the overlay (outside the highlight) to close.

#### 2. Auto-Adjustments
- In the step configuration array, each step can have an optional `onEnter` and `onLeave` callback.
- `onEnter` will be used to:
  - Simulate clicks on preset buttons (`document.querySelector('.preset-btn').click()`).
  - Expand `<details>` elements (`element.open = true`).
  - Update a range slider and dispatch a `change` event to trigger the Three.js viewer update.

#### 3. 3D Model Glowing (Three.js Integration)
- Add `focus` and `mouseenter` event listeners to the input fields in the sidebar.
- Map input field IDs (e.g., `plate_x`, `electrode_x`) to their corresponding Three.js mesh names in the `viewer`.
- When an input is focused:
  - Traverse the Three.js scene to find the mapped mesh.
  - Apply an `Emissive` material property (e.g., `material.emissive = new THREE.Color(0x23B14D)`) to make it "glow".
- When focus is lost (`blur`), reset the emissive color to black (`0x000000`).

#### 4. CSS Styling
- Add a `.tutorial-active` class to the `body` to disable scrolling or unwanted interactions if necessary.
- Style the tooltip to match the existing UI:
  ```css
  #tutorial-tooltip {
      background: var(--bg-sidebar);
      border: 1px solid var(--accent-green);
      color: var(--text-light);
      border-radius: 8px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.8);
      /* ... */
  }
  ```

### Backend (FastAPI)
- **No significant backend changes required.** The tutorial is entirely a client-side UX feature. 
- *Optional:* If we want to remember whether a user has seen the tutorial, we can use `localStorage` on the frontend (e.g., `localStorage.setItem('hasSeenTutorial', 'true')`), avoiding the need for a database or backend state.

## Execution Steps

1. **Add `tutorial.css` and `tutorial.js`** files to the `app/static/` directory.
2. **Link the files** in `app/static/index.html`.
3. **Add a "Help / Tutorial" button** to the UI (perhaps next to the JSON toggle) to manually trigger the walkthrough.
4. **Implement the mapping** between form inputs and Three.js meshes for the "glow" effect.
5. **Write the step configurations** with the specified texts and target elements.
6. **Test** the positioning, auto-adjustments, and Three.js interactions.

---

## Implementation Status (Completed)

This feature has been fully implemented natively into the frontend, adhering strictly to the dark mode and `--accent-green` aesthetics without relying on external UI libraries.

### Files Modified & Created:
- **`app/static/tutorial.js` (NEW)**: Created the core `TutorialWalkthrough` engine. This class handles the step-by-step logic, dynamically positioning the tooltip relative to target elements using `getBoundingClientRect`, creating the darkened overlay (`#tutorial-highlighter`), and running `onEnter`/`onLeave` actions (e.g., auto-sliding the Z-axis, clicking presets). It also integrates with Three.js to apply a green Emissive glow to meshes when corresponding inputs are focused.
- **`app/static/tutorial.css` (NEW)**: Defined the styles for the tutorial components (`#tutorial-tooltip`, `.tutorial-btn`, `#tutorial-highlighter`), utilizing the existing CSS variables for seamless visual integration.
- **`app/static/index.html` (MODIFIED)**: Injected `<link rel="stylesheet" href="/static/tutorial.css">` and `<script src="/static/tutorial.js"></script>`. Added the `Help / Tutorial` button to the `.header-container` and wrapped the preset buttons in a `#presets-container` for easier targeting.
