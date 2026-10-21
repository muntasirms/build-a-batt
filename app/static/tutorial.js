const tutorialSteps = [
    {
        target: null,
        content: `<h3>Welcome to Build a Batt</h3>
        <p>A flow battery prototyping platform that allows you to generate and share design files for flow batteries of any size, hook up to any bolt, or connect to any plumbing - from research prototypes, to large scale reactor cells.</p>
        <p>On this page, you'll be able to choose the design properties of your cell, do some QA to make sure the cell is a valid geometry, get some first-pass performance estimates (in progress!), and then generate your design files to fabricate the cell.</p>`
    },
    {
        target: '#presets-container',
        content: `<h3>Presets</h3>
        <p>At the top, you can select from three different pre-built cell geometries that replicate the dimensions of other open hardware flow cells - the <a href="https://chemrxiv.org/doi/full/10.26434/chemrxiv.15002143/v1" target="_blank" style="color:var(--accent-green)">MIT Gen2 cell</a> is a popular research-scale prototype, the <a href="https://codeberg.org/FBRC/RFB-large-format-cell" target="_blank" style="color:var(--accent-green)">FBRC large format</a> is a medium-size cell for pilot testing, and Big Stack is a placeholder example of a large stack.</p>
        <p>You can select one of these and export the design files, or continue to build your own custom cell to fit your specs.</p>`,
        onEnter: () => {
            const btn = document.querySelector('button[onclick="applyPreset(\'MIT Gen2\')"]');
            if(btn) btn.click();
        }
    },
    {
        target: 'details:nth-of-type(1)', 
        content: `<h3>Plate Dimensions & Area</h3>
        <p>For more customization, on the left, you'll find parameters organized by category. Plate dimensions dictate the footprint of the cell, the endplate dimensions, electrode superficial surface area, and electrode thickness.</p>`,
        onEnter: () => {
            const details = document.querySelectorAll('details')[0];
            if(details) details.open = true;
        }
    },
    {
        target: 'details:nth-of-type(2)',
        content: `<h3>Manifolds & Channels</h3>
        <p>Manifolds and channels settings allow you to change how the flow distributes from the inlet of the flow frame through the width of the electrode area - ideally allowing for even flow of liquid across the electrode area.</p>
        <p>There are options to change the hydraulic and electronic lengthscales from the inlet to the electrode, allowing you to tune pressure drop, shunt currents, and even flow distribution.</p>`,
        onEnter: () => {
            const details = document.querySelectorAll('details')[1];
            if(details) details.open = true;
        }
    },
    {
        target: '#hardware-ports-details',
        content: `<h3>Hardware & Ports</h3>
        <p>The hardware & ports section defines how your cell stack interfaces with the rest of your system - from sizing of current collector tabs and bores, to stack bolt hole diameters, and plumbing hookups (like threaded holes or hose-barbs).</p>`,
        onEnter: () => {
            const details = document.getElementById('hardware-ports-details') || document.querySelectorAll('details')[2];
            if(details) details.open = true;
        }
    },
    {
        target: '#sidebar',
        content: `<h3>Interactive Exploration</h3>
        <p>Explore and fiddle with the different parameters! When selecting or editing a variable, the corresponding part of the model will glow. Knowing your target power output and hardware dimensions will help.</p>
        <p><i>(Note: A guide for plumbing and a live power output estimate calculator will be available here soon!).</i></p>`
    },
    {
        target: '#viewer',
        content: `<h3>Live Wireframe</h3>
        <p>As you update a parameter, a wireframe outline will live-update. This allows you to check if geometries are broken or channels intersect with each other and to directly see how parameter changes influence the cell geometry.</p>`
    },
    {
        target: '#explode-control',
        content: `<h3>Explode View</h3>
        <p>You can look at individual parts and explode the z-axis to look at the cell's internal components.</p>`,
        onEnter: function() {
            const slider = document.getElementById('explode-slider');
            if (slider) {
                let val = 0;
                let increasing = true;
                this.explodeInterval = setInterval(() => {
                    if (increasing) { val += 5; if (val >= 100) increasing = false; }
                    else { val -= 5; if (val <= 0) increasing = true; }
                    slider.value = val;
                    slider.dispatchEvent(new Event('input'));
                }, 50);
            }
        },
        onLeave: function() {
            if (this.explodeInterval) clearInterval(this.explodeInterval);
            const slider = document.getElementById('explode-slider');
            if (slider) {
                slider.value = 0;
                slider.dispatchEvent(new Event('input'));
            }
        }
    },
    {
        target: '#generate-btn',
        content: `<h3>Generate Assembly</h3>
        <p>Once you're ready to look at the 3D rendering, hit 'Generate Assembly', which will generate your 3D design files and display them in the model viewer.</p>`,
        onEnter: () => {
            const btn = document.getElementById('generate-btn');
            if(btn) {
                btn.style.transform = 'scale(1.05)';
                btn.style.boxShadow = '0 0 15px var(--accent-green)';
            }
        },
        onLeave: () => {
            const btn = document.getElementById('generate-btn');
            if(btn) {
                btn.style.transform = '';
                btn.style.boxShadow = '';
            }
        }
    },
    {
        target: '#export-json-btn',
        content: `<h3>Export & Share</h3>
        <p>Hit 'Export & Copy' at the top to copy the settings for your specific build. This copies a JSON file containing all the parameters for your cell to your clipboard.</p>
        <p>You can share this JSON with others to reproduce your exact cell, or document it for your own records. Another user can paste this JSON into the import box at the top to load the same parameters into the interface.</p>`,
        onEnter: () => {
            const section = document.getElementById('json-import-section');
            if (section) section.style.display = 'block';
        }
    },
    {
        target: '#download-btn',
        content: `<h3>Download Files</h3>
        <p>Once you're happy with your design, scroll to the bottom to download a zip file with 3D files (STL/STEP) if 3D printing cells, and 2D (DXF) if sheet cutting cell parts.</p>
        <p>Proceed to our build page for our documentation and tips on fabricating and assembling your cell (in progress!)!</p>`,
        onEnter: () => {
            const partsList = document.getElementById('parts-list');
            if (partsList) partsList.style.display = 'block'; 
        },
        onLeave: () => {
            const partsList = document.getElementById('parts-list');
            if (partsList) partsList.style.display = 'none'; 
        }
    }
];

class TutorialWalkthrough {
    constructor(steps) {
        this.steps = steps;
        this.currentStepIndex = 0;
        this.isActive = false;
        
        this.createElements();
        this.attachEventListeners();
    }
    
    createElements() {
        this.blocker = document.createElement('div');
        this.blocker.id = 'tutorial-overlay-blocker';
        
        this.highlighter = document.createElement('div');
        this.highlighter.id = 'tutorial-highlighter';
        
        this.tooltip = document.createElement('div');
        this.tooltip.id = 'tutorial-tooltip';
        this.tooltip.innerHTML = `
            <button class="tutorial-close">&times;</button>
            <div id="tutorial-content"></div>
            <div class="tutorial-btn-group">
                <button class="tutorial-btn" id="tutorial-prev">Previous</button>
                <span class="tutorial-step-counter" id="tutorial-counter"></span>
                <button class="tutorial-btn primary" id="tutorial-next">Next</button>
            </div>
        `;
        
        document.body.appendChild(this.blocker);
        document.body.appendChild(this.highlighter);
        document.body.appendChild(this.tooltip);
        
        this.contentEl = document.getElementById('tutorial-content');
        this.prevBtn = document.getElementById('tutorial-prev');
        this.nextBtn = document.getElementById('tutorial-next');
        this.counterEl = document.getElementById('tutorial-counter');
        this.closeBtn = this.tooltip.querySelector('.tutorial-close');
    }
    
    attachEventListeners() {
        this.nextBtn.addEventListener('click', () => this.nextStep());
        this.prevBtn.addEventListener('click', () => this.prevStep());
        this.closeBtn.addEventListener('click', () => this.stop());
        this.blocker.addEventListener('click', () => this.stop());
        
        document.addEventListener('keydown', (e) => {
            if (this.isActive) {
                if (e.key === 'Escape') this.stop();
                if (e.key === 'ArrowRight') this.nextStep();
                if (e.key === 'ArrowLeft') this.prevStep();
            }
        });
        
        window.addEventListener('resize', () => {
            if (this.isActive) this.renderStep();
        });
    }
    
    start() {
        this.currentStepIndex = 0;
        this.isActive = true;
        this.blocker.style.display = 'block';
        this.highlighter.style.display = 'block';
        this.tooltip.style.display = 'block';
        document.body.classList.add('tutorial-active');
        this.renderStep();
    }
    
    stop() {
        this.isActive = false;
        this.blocker.style.display = 'none';
        this.highlighter.style.display = 'none';
        this.tooltip.style.display = 'none';
        document.body.classList.remove('tutorial-active');
        
        const step = this.steps[this.currentStepIndex];
        if (step && step.onLeave) step.onLeave();
    }
    
    nextStep() {
        const step = this.steps[this.currentStepIndex];
        if (step && step.onLeave) step.onLeave();
        
        document.querySelectorAll('details').forEach(d => d.open = false);
        
        if (this.currentStepIndex < this.steps.length - 1) {
            this.currentStepIndex++;
            this.renderStep();
        } else {
            this.stop();
        }
    }
    
    prevStep() {
        const step = this.steps[this.currentStepIndex];
        if (step && step.onLeave) step.onLeave();
        
        document.querySelectorAll('details').forEach(d => d.open = false);
        
        if (this.currentStepIndex > 0) {
            this.currentStepIndex--;
            this.renderStep();
        }
    }
    
    renderStep() {
        const step = this.steps[this.currentStepIndex];
        
        this.contentEl.innerHTML = step.content;
        this.counterEl.textContent = `${this.currentStepIndex + 1} / ${this.steps.length}`;
        
        this.prevBtn.style.visibility = this.currentStepIndex === 0 ? 'hidden' : 'visible';
        this.nextBtn.textContent = this.currentStepIndex === this.steps.length - 1 ? 'Finish' : 'Next';
        
        if (step.onEnter) step.onEnter();
        
        if (!step.target) {
            this.highlighter.style.opacity = '0';
            this.tooltip.classList.add('tutorial-modal-center');
            this.tooltip.style.top = '';
            this.tooltip.style.left = '';
        } else {
            this.tooltip.classList.remove('tutorial-modal-center');
            const targetEl = document.querySelector(step.target);
            if (targetEl) {
                targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' });
                
                setTimeout(() => {
                    const rect = targetEl.getBoundingClientRect();
                    const padding = 8;
                    
                    this.highlighter.style.top = `${rect.top + window.scrollY - padding}px`;
                    this.highlighter.style.left = `${rect.left + window.scrollX - padding}px`;
                    this.highlighter.style.width = `${rect.width + padding * 2}px`;
                    this.highlighter.style.height = `${rect.height + padding * 2}px`;
                    this.highlighter.style.opacity = '1';
                    
                    const ttRect = this.tooltip.getBoundingClientRect();
                    let ttTop = rect.top + window.scrollY;
                    let ttLeft = rect.right + window.scrollX + padding + 15;
                    
                    if (ttLeft + ttRect.width > window.innerWidth) {
                        ttLeft = rect.left + window.scrollX - padding - ttRect.width - 15;
                    }
                    if (ttLeft < 0) {
                        ttLeft = rect.left + window.scrollX;
                        ttTop = rect.bottom + window.scrollY + padding + 15;
                    }
                    if (step.target === '#viewer') {
                        ttTop = rect.top + window.scrollY + 50;
                        ttLeft = rect.left + window.scrollX + 50;
                    }
                    
                    // Keep tooltip within vertical viewport bounds
                    const bottomOverflow = (ttTop - window.scrollY) + ttRect.height - window.innerHeight;
                    if (bottomOverflow > 0) {
                        ttTop -= (bottomOverflow + 15);
                    }

                    this.tooltip.style.top = `${ttTop}px`;
                    this.tooltip.style.left = `${ttLeft}px`;
                }, 100);
            }
        }
    }
}

// Initialize Tutorial directly
window.tutorial = new TutorialWalkthrough(tutorialSteps);

const tutorialBtn = document.getElementById('start-tutorial-btn');
if (tutorialBtn) {
    tutorialBtn.addEventListener('click', () => {
        window.tutorial.start();
    });
}

// Three.js Glow Setup
const inputs = document.querySelectorAll('#param-form input[type="number"], #param-form input[type="text"], #param-form select');

inputs.forEach(input => {
    input.addEventListener('focus', () => {
        highlightMesh(input.id, true);
    });
    input.addEventListener('blur', () => {
        highlightMesh(input.id, false);
    });
});

function highlightMesh(inputId, isFocused) {
    const glowColor = new THREE.Color(0x23B14D);
    const defaultColor = new THREE.Color(0x000000);
    
    if (typeof wireframes !== 'undefined') {
        wireframes.forEach(wf => {
            if (wf.material) {
                if (isFocused) {
                    if (!wf.userData.originalColor) wf.userData.originalColor = wf.material.color.clone();
                    wf.material.color = glowColor;
                } else {
                    if (wf.userData.originalColor) {
                        wf.material.color = wf.userData.originalColor;
                    } else {
                        wf.material.color = new THREE.Color(0xffffff);
                    }
                }
            }
        });
    }

    if (typeof loadedMeshes !== 'undefined') {
        loadedMeshes.forEach(mesh => {
            if (mesh.material) {
                if (isFocused) {
                    if (!mesh.userData.originalEmissive) {
                        mesh.userData.originalEmissive = mesh.material.emissive ? mesh.material.emissive.clone() : new THREE.Color(0x000000);
                    }
                    mesh.material.emissive = glowColor;
                } else {
                    if (mesh.userData.originalEmissive) {
                        mesh.material.emissive = mesh.userData.originalEmissive;
                    }
                }
            }
        });
    }
}
