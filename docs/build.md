# Interactive Build Guide

Welcome! If you're here, we're assuming you've already played with the [Build a Batt Webapp](../) and generated your design files. 

For your convenience, plug in the JSON you exported below to generate an interactive, animated 3D build guide tailored to your exact cell dimensions!

<div class="build-guide-container">
    <!-- Scrollable Steps -->
    <div class="build-guide-steps">
        <div class="build-step active" id="step-0">
            <h3>1. Welcome & Import</h3>
            <p>Paste your JSON configuration below and hit <strong>Load Assembly</strong>. This will pull your exact geometries from the backend to visualize the assembly.</p>
            <textarea id="bg-json-input" rows="6" placeholder='{"plate_x": 200, ...}'></textarea>
            <button class="bg-btn" id="bg-load-btn">Load Assembly</button>
        </div>
        
        <div class="build-step" id="step-1">
            <h3>2. Materials Overview</h3>
            <p>Each component serves a different role, and has different material requirements. Everything can be sheet cut except the flow frame (if using walled manifold) and endplate (if using hose barbs).</p>
            <ul>
                <li><strong>Gaskets:</strong> Need to be flexible (e.g. EPDM, Viton).</li>
                <li><strong>Current Collectors:</strong> Needs to be conductive (e.g. Copper/Aluminum). You might want to sheet-cut Grafoil and stick it on.</li>
                <li><strong>Grommets:</strong> Need to be slightly thicker than the current collector plates to seal properly.</li>
                <li><strong>Separators:</strong> Depending on the chemistry, they might be size-exclusion separators or ion-selective membranes.</li>
            </ul>
        </div>
        
        <div class="build-step" id="step-2">
            <h3>3. Hardware Preparation</h3>
            <p>Screw one nut onto each bolt. We'll simulate this by dropping a nut onto each of the 4 corner bolts.</p>
        </div>
        
        <div class="build-step" id="step-3">
            <h3>4. Base Assembly</h3>
            <p>Insert the bolts into the bottom endplate. Make sure they are seated flush.</p>
        </div>
        
        <div class="build-step" id="step-4">
            <h3>5. Stacking the Sandwich</h3>
            <p>Now we begin stacking the internal components on the bolts. Keep track of which side is facing up (consider adding a nick-mark to the corner of your flow frame for alignment).</p>
            <p><strong>Order:</strong> Current Collector &rarr; Grommets &rarr; Gasket &rarr; Flow Frame &rarr; Separator ...</p>
        </div>
        
        <div class="build-step" id="step-5">
            <h3>6. Torque Down</h3>
            <p>Place the final endplate on top, add washers and nuts, and tighten the bolts to the specified torque. Tighten in a star pattern for even compression.</p>
        </div>
        
        <div class="build-step" id="step-6">
            <h3>7. Plumbing & Leak Test</h3>
            <p>Thread your NPT fittings or connect tubing to the hose barbs. Before running active chemicals, run a hydro-test with water to verify that all gaskets are sealing correctly and there are no external leaks.</p>
            <p><strong>Go!</strong></p>
        </div>
    </div>

    <!-- Sticky 3D Viewer -->
    <div class="build-guide-viewer">
        <div id="bg-canvas-container">
            <div id="bg-loading">Loading Parts...</div>
        </div>
    </div>
</div>
