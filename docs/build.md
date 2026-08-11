# Build-a-Batt Interactive Stack Assembly Guide

Welcome! If you're here, we're assuming you've already played with the [Build a Batt Webapp](../) and generated your design files. 

For your convenience, plug in the JSON associated with your build below to generate an interactive, animated 3D build guide tailored to your exact cell dimensions!

<div class="build-guide-container">
    <!-- Scrollable Steps -->
    <div class="build-guide-steps">
        <div class="build-step active" id="step-0">
            <h3>1. Welcome & Import</h3>
            <p>Paste your JSON configuration below and hit <strong>Load Assembly</strong>. This will pull your exact geometries visualize the assembly.</p>
            <textarea id="bg-json-input" rows="6" placeholder='{"plate_x": 200, ...}'></textarea>
            <button class="bg-btn" id="bg-load-btn">Load Assembly</button>
        </div>
        
        <div class="build-step" id="step-1">
            <h3>2. Materials Overview</h3>
            <p>Each component serves a different role, and has different material requirements depending on its purpose (i.e. sealing vs conducting), but all must be compatible with your electrolyte. Everything can be sheet cut except the flow frame (if using walled manifold) and endplate (if using hose barbs).</p>
            <ul>
                <li><strong>Gaskets:</strong> Need to be flexible and compressible to seal fluid in the cell. Ideally shore ~70-90. (e.g. EPDM, Viton, or 3D printed with TPU or foaming TPU). We'll provide a guide on fabricating custom gaskets (in progress!)</li>
                <li><strong>Current Collectors:</strong> Needs to be conductive (e.g. Copper/Aluminum) but corrosion resistant (e.g. graphite plates or composite). Can sheet cut metal plates and then adhere graphite foil of the same geometry to each side to prevent direct contact of the electrolyte with the current collector metal plates (though this risks delamination or pinhole defects during operation).</li>
                <li><strong>Grommets:</strong> Need to be inert to the electrolyte, and ideally slightly thicker than the current collector plates to seal and prevent electrolyte contact with the current collector. (e.g. EPDM, Viton, PP/PE, TPU).</li>
                <li><strong>Separators:</strong> Depending on the chemistry, they might be size-exclusion separators or ion-selective membranes.</li>
            </ul>
        </div>
        
        <div class="build-step" id="step-2">
            <h3>3. Hardware Preparation</h3>
            <p>Screw one nut onto each bolt and face them upwards for the first endplate to be placed. Alternatively, insert each bolt through the bolt-holes in the endplate, and face the bolt shafts upwards.</p>
        </div>
        
        <div class="build-step" id="step-3">
            <h3>4. Base Assembly</h3>
            <p>Insert the bolts into the bottom endplate. Make sure they are seated flush.</p>
        </div>
        
        <div class="build-step" id="step-stack-1">
            <h3>5. Bottom Current Collector</h3>
            <p>Place the endplate current collector onto the bolts.</p>
        </div>
        <div class="build-step" id="step-stack-1-grommet">
            <h3>6. Bottom Grommets</h3>
            <p>Press fit the grommets into the manifold ports of the current collector. They should sit flush with the plate surface. If using graphite-foil laminated plates, ensure the graphite foil is folded into the grommets to avoid delamination during cell operation.</p>
        </div>
        <div class="build-step" id="step-stack-2">
            <h3>7. First Gasket</h3>
            <p>Place the first gasket over the endplate current collector.</p>
        </div>
        <div class="build-step" id="step-stack-3">
            <h3>8. Anode Flow Frame</h3>
            <p>Place the anode flow frame. Note the direction of the flow channels and how diagonally opposite ports are associated with one electrolyte. The cathode flow frame will be flipped to hydraulically isolate its electrolyte.</p>
        </div>
        <div class="build-step" id="step-stack-4">
            <h3>9. Inner Gasket</h3>
            <p>Place the inner gasket.</p>
        </div>
        <div class="build-step" id="step-stack-5">
            <h3>10. Separator</h3>
            <p>Carefully lay down the separator (membrane). Ensure it is flat and free of wrinkles. For particularly thin separators (<25 microns), consider wetting the separator with electrolyte to make it easier to handle. Once wetted, it's easier to press the edges to stick and flatten against the gasket below.</p>
        </div>
        <div class="build-step" id="step-stack-6">
            <h3>11. Inner Gasket</h3>
            <p>Place the gasket on top of the separator.</p>
        </div>
        <div class="build-step" id="step-stack-7">
            <h3>12. Cathode Flow Frame</h3>
            <p>Place the cathode flow frame. Notice how it is flipped 180 degrees in the XZ plane relative to the anode so the channels remain hydraulically isolated. The inlet and outlet ports here connect to the isolated ports on the anode flow frame so each electrolyte can flow through the stack to the appropriate flow frames.</p>
        </div>
        <div class="build-step" id="step-stack-8">
            <h3>13. Bipolar Plate Gasket</h3>
            <p>Place the gasket that seals against the bipolar plate.</p>
        </div>
        <div class="build-step" id="step-stack-9">
            <h3>14. Bipolar Plate</h3>
            <p>Place the bipolar current collector. This is the end of the first stack in this two-stack cell. Additional stacks can be built off of a bipolar plate by repeating steps 2-15 until ending with a top endplate current collector.</p>
        </div>
        <div class="build-step" id="step-stack-9-grommet">
            <h3>15. Bipolar Grommets</h3>
            <p>Press fit the grommets into the bipolar plate. If using laminated plates, note that the graphite foil is tucked into the grommet holes just as in the endplate current collector grommets</p>
        </div>
        <div class="build-step" id="step-stack-10">
            <h3>16. Second Cell: Anode Gasket</h3>
            <p>Place the first gasket for the second cell.</p>
        </div>
        <div class="build-step" id="step-stack-11">
            <h3>17. Second Cell: Anode</h3>
            <p>Place the second anode flow frame. Note that this cell is hydraulically in parallel with the first anode flow frame - this will be true of all anode flow frames in the stack.</p>
        </div>
        <div class="build-step" id="step-stack-12">
            <h3>18. Second Cell: Inner Gasket</h3>
            <p>Place the next gasket.</p>
        </div>
        <div class="build-step" id="step-stack-13">
            <h3>19. Second Cell: Separator</h3>
            <p>Place the second separator.</p>
        </div>
        <div class="build-step" id="step-stack-14">
            <h3>20. Second Cell: Inner Gasket</h3>
            <p>Place the next gasket.</p>
        </div>
        <div class="build-step" id="step-stack-15">
            <h3>21. Second Cell: Cathode</h3>
            <p>Place the second cathode flow frame (flipped 180 degrees in the XZ plane as before). Note that this cell is hydraulically in parallel with the first cathode flow frame - this will be true of all cathode flow frames in the stack.</p>
        </div>
        <div class="build-step" id="step-stack-16">
            <h3>22. Top Current Collector Gasket</h3>
            <p>Place the final gasket.</p>
        </div>
        <div class="build-step" id="step-stack-16-grommet">
            <h3>23. Top Current Collector</h3>
            <p>Place the top endplate current collector (flipped).</p>
        </div>
        <div class="build-step" id="step-stack-16-grommet-2">
            <h3>24. Top Grommets</h3>
            <p>Press fit the top grommets.</p>
        </div>
        
        <div class="build-step" id="step-5">
            <h3>25. Torque Down</h3>
            <p>Place the final endplate on top, add washers and nuts, and tighten the bolts to the specified torque. Tighten in a star pattern for even compression.</p>
        </div>
        
        <div class="build-step" id="step-6">
            <h3>7. Plumbing & Leak Test</h3>
            <p>If using hose-barb fittings on the endplates, you can immediately press-fit tubing. If not, the four inlet port holes in each flow frame will ideally be sized around a threaded plumbing standard - tap each hole, and thread to your plumbing setup. Note that the anode inlet is on the diagonal and opposite side as the anode outlet, and vice versa for the cathode. If using threaded fittings, this means that there can either be 2 inlets and outlets for each electrolyte, or that four of the ports will need to be dead-ended. Before running active chemicals, run a leak test with water to verify that all gaskets are sealing correctly and there are no external leaks.</p>
            <p><strong>Go forth and run your flow battery! Additional guides for plumbing, chemistry choice, and operation are in progress.</strong></p>
        </div>
    </div>

    <!-- Sticky 3D Viewer -->
    <div class="build-guide-viewer">
        <div id="bg-canvas-container">
            <div id="bg-loading">Loading Parts...</div>
        </div>
    </div>
</div>
