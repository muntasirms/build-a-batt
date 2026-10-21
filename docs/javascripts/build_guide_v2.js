let scene, camera, renderer, controls;
let parts = {};
let currentStepId = "step-0";
let targetZOffsets = {}; 
let layoutParams = null;
let labels = {};

const fileList = ["end_plate.stl", "endplate_cc.stl", "gasket.stl", "flow_frame.stl", "bipolar_cc.stl", "grommet.stl"];
const materialColors = {
    "end_plate": 0x333333,
    "endplate_cc": 0xB87333, 
    "gasket": 0x111111,
    "flow_frame": 0x222222,
    "flow_frame_middle": 0x1565C0,
    "flow_frame_diluate": 0x2E7D32,
    "bipolar_cc": 0x555555, 
    "grommet": 0x888888,
    "separator": 0xdddddd, 
    "separator_aem": 0xAB47BC,
    "separator_cem": 0xFFA726,
    "hardware": 0xaaaaaa
};

document.addEventListener('DOMContentLoaded', () => {
    const container = document.getElementById('bg-canvas-container');
    if (!container) return;
    container.style.position = 'relative'; // Ensure labels absolute position works

    initThreeJS(container);
    
    document.getElementById('bg-load-btn').addEventListener('click', async () => {
        const val = document.getElementById('bg-json-input').value;
        if (!val) return;
        try {
            const params = JSON.parse(val);
            document.getElementById('bg-loading').style.display = 'block';
            await generateAndLoadParts(params);
            document.getElementById('bg-loading').style.display = 'none';
            
            generateHardware();
            
            setupIntersectionObserver();
            setStepState("step-0");
        } catch(e) {
            alert("Error: " + e);
            document.getElementById('bg-loading').style.display = 'none';
        }
    });
});

function initThreeJS(container) {
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0x1a1a1a);
    
    const grid = new THREE.GridHelper(500, 50, 0x444444, 0x222222);
    grid.rotation.x = Math.PI / 2;
    scene.add(grid);

    scene.add(new THREE.AmbientLight(0xffffff, 0.6));
    const dirLight = new THREE.DirectionalLight(0xffffff, 0.8);
    dirLight.position.set(100, 100, 200);
    scene.add(dirLight);

    camera = new THREE.PerspectiveCamera(45, container.clientWidth / container.clientHeight, 1, 5000);
    camera.position.set(0, -350, 300);
    camera.up.set(0, 0, 1);

    renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(container.clientWidth, container.clientHeight);
    container.appendChild(renderer.domElement);

    controls = new THREE.OrbitControls(camera, renderer.domElement);
    controls.enableDamping = true;

    window.addEventListener('resize', () => {
        camera.aspect = container.clientWidth / container.clientHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(container.clientWidth, container.clientHeight);
    });

    requestAnimationFrame(animate);
}

function createLabel(id, text) {
    if (!labels[id]) {
        const el = document.createElement('div');
        el.id = id;
        el.className = 'part-label';
        el.innerText = text;
        el.style.position = 'absolute';
        el.style.color = '#4ade80';
        el.style.background = 'rgba(0,0,0,0.8)';
        el.style.padding = '4px 8px';
        el.style.borderRadius = '4px';
        el.style.fontFamily = 'monospace';
        el.style.fontSize = '12px';
        el.style.pointerEvents = 'none';
        el.style.transform = 'translate(-50%, -50%)';
        el.style.border = '1px solid #4ade80';
        el.style.zIndex = '10';
        document.getElementById('bg-canvas-container').appendChild(el);
        labels[id] = el;
    }
    return labels[id];
}

function updateLabelPosition(id, mesh, xOffset = 0, yOffset = 0) {
    const el = labels[id];
    if (!el) return;
    if (!mesh.visible) {
        el.style.display = 'none';
        return;
    }
    el.style.display = 'block';
    
    const pos = new THREE.Vector3();
    mesh.getWorldPosition(pos);
    pos.x += xOffset;
    pos.y += yOffset;
    pos.project(camera);
    
    const container = document.getElementById('bg-canvas-container');
    const x = (pos.x * .5 + .5) * container.clientWidth;
    const y = (pos.y * -.5 + .5) * container.clientHeight;
    
    el.style.left = `${x}px`;
    el.style.top = `${y}px`;
}

function hideAllLabels() {
    Object.values(labels).forEach(el => el.style.display = 'none');
}

async function generateAndLoadParts(params) {
    const res = await fetch('/generate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params)
    });
    if (!res.ok) throw new Error("Failed to generate parts from backend");
    const data = await res.json();
    const sessionId = data.session_id;

    const wfRes = await fetch('/wireframe', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(params)
    });
    layoutParams = await wfRes.json();

    Object.values(parts).forEach(arr => {
        arr.forEach(mesh => {
            scene.remove(mesh);
            if (mesh.geometry) mesh.geometry.dispose();
            if (mesh.material) mesh.material.dispose();
        });
    });
    parts = {};

    const activeFileList = [...fileList];
    if (params.cell_architecture === "fcdi_3" || params.cell_architecture === "fcdi_4") {
        activeFileList.push("flow_frame_middle.stl");
    }
    if (params.cell_architecture === "fcdi_4") {
        activeFileList.push("flow_frame_diluate.stl");
    }

    const loader = new THREE.STLLoader();
    const loadedGeoms = {};
    for (const file of activeFileList) {
        const url = `/download/${sessionId}/${file}`;
        const geom = await new Promise((resolve, reject) => {
            loader.load(url, resolve, undefined, reject);
        });
        geom.computeBoundingBox();
        if (file === "grommet.stl") {
            geom.translate(0, 0, -geom.boundingBox.min.z);
        } else {
            geom.translate(-layoutParams.plate_x / 2, -layoutParams.plate_y / 2, -geom.boundingBox.min.z);
        }
        loadedGeoms[file.replace('.stl', '')] = geom;
    }

    if (loadedGeoms["bipolar_cc"]) {
        loadedGeoms["separator"] = loadedGeoms["bipolar_cc"].clone();
    }

    const stackDef = [];
    const numCells = parseInt(params.num_cells) || 1;
    const isFcdi3 = params.cell_architecture === "fcdi_3";
    const isFcdi4 = params.cell_architecture === "fcdi_4";
    const midPairs = parseInt(params.middle_chamber_pairs) || 1;

    stackDef.push({ key: "end_plate", rotX: Math.PI, title: "Bottom Endplate", desc: "Insert the bolts into the bottom endplate. Make sure they are seated flush." });
    stackDef.push({ key: "endplate_cc", grommets: true, title: "Bottom Current Collector", desc: "Place the endplate current collector onto the bolts." });
    stackDef.push({ key: "gasket", title: "First Gasket", desc: "Place the first gasket over the endplate current collector." });

    for (let c = 0; c < numCells; c++) {
        const prefix = numCells > 1 ? `Cell ${c + 1}: ` : "";
        stackDef.push({ key: "flow_frame", title: `${prefix}Anode Flow Frame`, desc: "Place the anode flow frame for the slurry electrolyte." });
        stackDef.push({ key: "gasket", title: `${prefix}Gasket`, desc: "Place sealing gasket." });

        if (isFcdi3) {
            stackDef.push({ key: "separator", subKey: "separator_aem", title: `${prefix}Separator (AEM)`, desc: "Carefully place the Anion Exchange Membrane (AEM)." });
            stackDef.push({ key: "gasket", title: `${prefix}Middle Gasket`, desc: "Place sealing gasket on top of AEM." });
            stackDef.push({ key: "flow_frame_middle", title: `${prefix}Middle Desalination Flow Frame`, desc: "Place the middle flow frame. Note orthogonal side ports and horizontal cross-flow." });
            stackDef.push({ key: "gasket", title: `${prefix}Middle Gasket`, desc: "Place sealing gasket on top of middle flow frame." });
            stackDef.push({ key: "separator", subKey: "separator_cem", title: `${prefix}Separator (CEM)`, desc: "Carefully place the Cation Exchange Membrane (CEM)." });
            stackDef.push({ key: "gasket", title: `${prefix}Cathode Gasket`, desc: "Place sealing gasket on top of CEM." });
        } else if (isFcdi4) {
            for (let p = 0; p < midPairs; p++) {
                const pairStr = midPairs > 1 ? ` (Pair ${p+1})` : "";
                stackDef.push({ key: "separator", subKey: "separator_aem", title: `${prefix}AEM${pairStr}`, desc: "Place Anion Exchange Membrane." });
                stackDef.push({ key: "gasket", title: `${prefix}Gasket`, desc: "Place sealing gasket." });
                stackDef.push({ key: "flow_frame_middle", title: `${prefix}Concentrate Frame${pairStr}`, desc: "Place Concentrate flow frame with horizontal cross-flow." });
                stackDef.push({ key: "gasket", title: `${prefix}Gasket`, desc: "Place sealing gasket." });
                stackDef.push({ key: "separator", subKey: "separator_cem", title: `${prefix}CEM${pairStr}`, desc: "Place Cation Exchange Membrane." });
                stackDef.push({ key: "gasket", title: `${prefix}Gasket`, desc: "Place sealing gasket." });
                stackDef.push({ key: "flow_frame_diluate", scaleX: -1, title: `${prefix}Diluate Frame${pairStr}`, desc: "Place Diluate flow frame with flipped orthogonal flow." });
                stackDef.push({ key: "gasket", title: `${prefix}Gasket`, desc: "Place sealing gasket." });
            }
        } else {
            stackDef.push({ key: "separator", title: `${prefix}Separator`, desc: "Carefully lay down the separator (membrane). Ensure it is flat and free of wrinkles." });
            stackDef.push({ key: "gasket", title: `${prefix}Inner Gasket`, desc: "Place the gasket on top of the separator." });
        }

        stackDef.push({ key: "flow_frame", scaleY: -1, title: `${prefix}Cathode Flow Frame`, desc: "Place the cathode flow frame (flipped 180 degrees in the XZ plane)." });
        stackDef.push({ key: "gasket", title: `${prefix}Outer Gasket`, desc: "Place sealing gasket." });

        if (c < numCells - 1) {
            stackDef.push({ key: "bipolar_cc", grommets: true, title: `Bipolar Plate ${c + 1}`, desc: "Place the bipolar current collector separating cells." });
            stackDef.push({ key: "gasket", title: "Bipolar Plate Gasket", desc: "Place sealing gasket against bipolar plate." });
        }
    }

    stackDef.push({ key: "endplate_cc", grommets: true, scaleY: -1, title: "Top Current Collector", desc: "Place the top endplate current collector (flipped)." });
    stackDef.push({ key: "end_plate", title: "Top Endplate", desc: "Place the top endplate on the stack." });

    parts["stack"] = [];
    parts["grommets"] = [];
    parts["overview"] = [];

    let stackIdx = 0;
    for (const item of stackDef) {
        const geom = loadedGeoms[item.key];
        if (!geom) continue;
        const colorKey = item.subKey || item.key;
        const mat = new THREE.MeshStandardMaterial({ color: materialColors[colorKey] || 0xdddddd, roughness: 0.6, metalness: 0.2 });
        const mesh = new THREE.Mesh(geom, mat);
        if (item.rotX) mesh.rotation.x = item.rotX;
        if (item.rotY) mesh.rotation.y = item.rotY;
        if (item.scaleY) mesh.scale.y = item.scaleY;
        if (item.scaleX) mesh.scale.x = item.scaleX;
        
        mesh.userData.stackIndex = stackIdx++;
        mesh.userData.name = item.title || item.key;
        
        geom.computeBoundingBox();
        mesh.userData.thickness = geom.boundingBox.max.z - geom.boundingBox.min.z;
        
        parts["stack"].push(mesh);
        scene.add(mesh);
        targetZOffsets[mesh.uuid] = 0;

        if (item.grommets && loadedGeoms["grommet"]) {
            const gGeom = loadedGeoms["grommet"];
            if (!gGeom.boundingBox) gGeom.computeBoundingBox();
            const gThick = gGeom.boundingBox.max.z - gGeom.boundingBox.min.z;
            const targetThick = mesh.userData.thickness;
            const zScale = targetThick / gThick;

            layoutParams.ports.forEach(pos => {
                const cx = pos[0] - layoutParams.plate_x / 2;
                const cy = pos[1] - layoutParams.plate_y / 2;
                const gMat = new THREE.MeshStandardMaterial({ color: materialColors["grommet"], roughness: 0.6 });
                const gMesh = new THREE.Mesh(gGeom, gMat);
                
                let gCx = cx; let gCy = cy;
                if (item.rotX) gCy = -gCy;
                if (item.rotY) gCx = -gCx;
                if (item.scaleY === -1) gCy = -gCy;
                gMesh.position.set(gCx, gCy, 0); 
                
                if (item.rotX) gMesh.rotation.x = item.rotX;
                if (item.rotY) gMesh.rotation.y = item.rotY;
                if (item.scaleY) gMesh.scale.y = item.scaleY;
                gMesh.scale.z = zScale;
                
                gMesh.userData.parentMesh = mesh; 
                parts["grommets"].push(gMesh);
                scene.add(gMesh);
                targetZOffsets[gMesh.uuid] = 0;
            });
        }
    }

    const uniqueKeys = ["end_plate", "endplate_cc", "gasket", "flow_frame", "bipolar_cc", "separator", "grommet"];
    if (loadedGeoms["flow_frame_middle"]) uniqueKeys.push("flow_frame_middle");
    if (loadedGeoms["flow_frame_diluate"]) uniqueKeys.push("flow_frame_diluate");
    uniqueKeys.forEach(k => {
        if (loadedGeoms[k]) {
            const mesh = new THREE.Mesh(loadedGeoms[k], new THREE.MeshStandardMaterial({ color: materialColors[k], roughness: 0.6 }));
            mesh.userData.name = k;
            parts["overview"].push(mesh);
            scene.add(mesh);
            targetZOffsets[mesh.uuid] = 0;
        }
    });

    renderBuildSteps(params, stackDef);
}

function renderBuildSteps(params, stackDef) {
    const container = document.querySelector('.build-guide-steps');
    if (!container) return;

    const welcome = document.getElementById('step-0');
    const materials = document.getElementById('step-1');
    const hardware = document.getElementById('step-2');

    container.innerHTML = '';
    if (welcome) container.appendChild(welcome);
    if (materials) container.appendChild(materials);
    if (hardware) container.appendChild(hardware);

    let stepNum = 4;
    stackDef.forEach((item, idx) => {
        const stepDiv = document.createElement('div');
        stepDiv.className = 'build-step';
        stepDiv.id = idx === 0 ? 'step-3' : `step-stack-${idx}`;
        stepDiv.innerHTML = `<h3>${stepNum++}. ${item.title}</h3><p>${item.desc}</p>`;
        container.appendChild(stepDiv);

        if (item.grommets) {
            const gDiv = document.createElement('div');
            gDiv.className = 'build-step';
            gDiv.id = `step-stack-${idx}-grommet`;
            const gText = (params.cell_architecture === 'fcdi_3' || params.cell_architecture === 'fcdi_4')
                ? 'Press fit the grommets into all 8 manifold ports (primary slurry and orthogonal side ports).'
                : 'Press fit the grommets into the manifold ports of the current collector. They should sit flush with the plate surface.';
            gDiv.innerHTML = `<h3>${stepNum++}. Grommets</h3><p>${gText}</p>`;
            container.appendChild(gDiv);
        }
    });

    const torqueDiv = document.createElement('div');
    torqueDiv.className = 'build-step';
    torqueDiv.id = 'step-5';
    torqueDiv.innerHTML = `<h3>${stepNum++}. Torque Down</h3><p>Thread the remaining nuts onto the bolts. Gradually tighten them in a criss-cross pattern using a torque wrench to ensure even compression across all gaskets and avoid pinch leaks.</p>`;
    container.appendChild(torqueDiv);

    const plumbingDiv = document.createElement('div');
    plumbingDiv.className = 'build-step';
    plumbingDiv.id = 'step-6';
    const plumbText = (params.cell_architecture === 'fcdi_3' || params.cell_architecture === 'fcdi_4')
        ? 'Connect tubing to the hose barbs or fittings. Connect the primary top/bottom ports to the electrode slurry loops, and connect the orthogonal side ports to the middle desalination stream loops.'
        : 'Connect tubing to the hose barbs or fittings. Ensure the positive electrolyte reservoir connects to the cathode ports and the negative electrolyte connects to the anode ports.';
    plumbingDiv.innerHTML = `<h3>${stepNum++}. Plumbing & Fluid Verification</h3><p>${plumbText}</p>`;
    container.appendChild(plumbingDiv);

    setupIntersectionObserver();
}

function generateHardware() {
    parts["bolts"] = [];
    parts["nuts_bottom"] = [];
    parts["nuts_top"] = [];
    
    if (!layoutParams) return;
    
    const r = layoutParams.bolt_dia / 2;
    const boltLength = 150; 
    
    const boltMat = new THREE.MeshStandardMaterial({ color: materialColors["hardware"], metalness: 0.8, roughness: 0.2 });
    const boltGeom = new THREE.CylinderGeometry(r, r, boltLength, 16);
    boltGeom.rotateX(Math.PI / 2);
    boltGeom.translate(0, 0, boltLength / 2 - 10);

    const nutGeom = new THREE.CylinderGeometry(r * 2.2, r * 2.2, 5, 6);
    nutGeom.rotateX(Math.PI / 2);

    layoutParams.bolts.forEach(pos => {
        const cx = pos[0] - layoutParams.plate_x / 2;
        const cy = pos[1] - layoutParams.plate_y / 2;
        
        const b = new THREE.Mesh(boltGeom, boltMat);
        b.position.set(cx, cy, 0);
        parts["bolts"].push(b);
        scene.add(b);
        targetZOffsets[b.uuid] = 0;

        const nb = new THREE.Mesh(nutGeom, boltMat);
        nb.position.set(cx, cy, 0);
        parts["nuts_bottom"].push(nb);
        scene.add(nb);
        targetZOffsets[nb.uuid] = 0;
        
        const nt = new THREE.Mesh(nutGeom, boltMat);
        nt.position.set(cx, cy, 0);
        parts["nuts_top"].push(nt);
        scene.add(nt);
        targetZOffsets[nt.uuid] = 0;
    });
}

function setupIntersectionObserver() {
    if (window.bgObserver) {
        window.bgObserver.disconnect();
    }
    const steps = document.querySelectorAll('.build-step');
    window.bgObserver = new IntersectionObserver(entries => {
        entries.forEach(entry => {
            if (entry.isIntersecting && entry.intersectionRatio >= 0.5) {
                steps.forEach(s => s.classList.remove('active'));
                entry.target.classList.add('active');
                setStepState(entry.target.id);
            }
        });
    }, { threshold: 0.5 });

    steps.forEach(s => window.bgObserver.observe(s));
}

function setStepState(stepId) {
    currentStepId = stepId;
    hideAllLabels();
    
    // Do NOT reset visibility if we are progressing through stack steps, to allow smooth falling animations
    // Only reset if jumping around (for simplicity, we always hide parts that shouldn't be visible later)
    let isOverview = (stepId === "step-0" || stepId === "step-1");
    let isHardware = (stepId === "step-2");
    let isBase = (stepId === "step-3");
    let isStack = stepId.startsWith("step-stack-");
    let isTorque = (stepId === "step-5");
    let isPlumbing = (stepId === "step-6");

    parts["overview"].forEach(m => m.visible = isOverview);
    
    if (isOverview) {
        let totalWidth = 0;
        parts["overview"].forEach(mesh => {
            mesh.geometry.computeBoundingBox();
            totalWidth += (mesh.geometry.boundingBox.max.x - mesh.geometry.boundingBox.min.x) * 1.2;
        });
        
        let xOffset = -totalWidth / 2;
        parts["overview"].forEach(mesh => {
            mesh.geometry.computeBoundingBox();
            const w = mesh.geometry.boundingBox.max.x - mesh.geometry.boundingBox.min.x;
            mesh.position.set(xOffset + w / 2, 0, 0);
            targetZOffsets[mesh.uuid] = 0;
            xOffset += w * 1.2;
            createLabel(`label_${mesh.userData.name}`, mesh.userData.name.replace('_', ' ').toUpperCase());
        });
    }

    let maxVisibleIdx = -1;
    let showGrommetsFor = -1;

    if (isBase) {
        maxVisibleIdx = 0;
    } else if (isStack) {
        const p = stepId.split("-");
        maxVisibleIdx = parseInt(p[2]);
        if (p.length > 3 && p[3].startsWith("grommet")) {
            showGrommetsFor = maxVisibleIdx;
        }
    } else if (isTorque || isPlumbing) {
        maxVisibleIdx = parts["stack"].length - 1;
        showGrommetsFor = maxVisibleIdx;
    }

    if (isHardware) {
        parts["stack"].forEach(m => m.visible = false);
        parts["grommets"].forEach(m => m.visible = false);
        parts["nuts_top"].forEach(m => m.visible = false);
        parts["bolts"].forEach(b => { b.visible = true; targetZOffsets[b.uuid] = 0; });
        parts["nuts_bottom"].forEach(n => { n.visible = true; targetZOffsets[n.uuid] = 40; n.position.z = 100; });
    } else if (maxVisibleIdx >= 0) {
        parts["bolts"].forEach(b => {
            b.visible = true;
            if (b.position.z === 0 || b.position.z === 100) b.position.z = -10;
            targetZOffsets[b.uuid] = 0;
        });
        parts["nuts_bottom"].forEach(n => { n.visible = true; targetZOffsets[n.uuid] = -8; if (n.position.z > 0) n.position.z = -8; });

        let zCursor = 0;
        parts["stack"].forEach((mesh, idx) => {
            if (idx > maxVisibleIdx) {
                mesh.visible = false;
                return;
            }
            
            let contribution = mesh.userData.thickness;
            let meshTargetZ = zCursor + (mesh.rotation.x !== 0 ? contribution : 0);
            
            if (!mesh.visible) {
                mesh.position.z = 200; // start high up for falling animation
                mesh.position.x = 0;
                mesh.position.y = 0;
                if (mesh.userData.name === "flow_frame" && mesh.scale.y === -1) {
                    mesh.rotation.y = Math.PI; // Start flipped
                    mesh.userData.animatingRotY = true;
                }
            }
            mesh.visible = true;
            targetZOffsets[mesh.uuid] = meshTargetZ;
            zCursor += contribution;

            if ((isStack || isBase) && idx === maxVisibleIdx && showGrommetsFor === -1) {
                createLabel(`label_${mesh.uuid}`, mesh.userData.name.replace('_', ' ').toUpperCase());
            }
        });

        parts["grommets"].forEach(g => {
            const parentIdx = g.userData.parentMesh.userData.stackIndex;
            if (parentIdx < maxVisibleIdx || (parentIdx === maxVisibleIdx && showGrommetsFor === maxVisibleIdx)) {
                if (!g.visible) {
                    g.position.z = 200;
                }
                g.visible = true;
                targetZOffsets[g.uuid] = targetZOffsets[g.userData.parentMesh.uuid];
            } else {
                g.visible = false;
            }
        });

        if (isStack && showGrommetsFor === maxVisibleIdx) {
            createLabel(`label_grommets_${maxVisibleIdx}`, "GROMMETS");
        }

        if (isTorque || isPlumbing) {
            parts["nuts_top"].forEach(n => { 
                if (!n.visible) n.position.z = 200;
                n.visible = true; 
                targetZOffsets[n.uuid] = zCursor; 
            });
        } else {
            parts["nuts_top"].forEach(n => { n.visible = false; });
        }
    } else {
        parts["stack"].forEach(m => m.visible = false);
        parts["bolts"].forEach(m => m.visible = false);
        parts["grommets"].forEach(m => m.visible = false);
        parts["nuts_bottom"].forEach(m => m.visible = false);
        parts["nuts_top"].forEach(m => m.visible = false);
    }
}

function animate() {
    requestAnimationFrame(animate);
    
    Object.values(parts).forEach(arr => {
        arr.forEach(mesh => {
            if (mesh.visible) {
                const target = targetZOffsets[mesh.uuid] || 0;
                mesh.position.z += (target - mesh.position.z) * 0.1;
            }
        });
    });

    if (currentStepId === "step-0" || currentStepId === "step-1") {
        if (layoutParams) {
            parts["overview"].forEach(mesh => {
                updateLabelPosition(`label_${mesh.userData.name}`, mesh, 0, layoutParams.plate_y / 2 + 30);
            });
        }
    } else if (currentStepId.startsWith("step-stack-") || currentStepId === "step-3") {
        if (layoutParams) {
            parts["stack"].forEach(mesh => {
                if (mesh.userData.animatingRotY) {
                    mesh.rotation.y += (0 - mesh.rotation.y) * 0.05;
                    if (Math.abs(mesh.rotation.y) < 0.01) {
                        mesh.rotation.y = 0;
                        mesh.userData.animatingRotY = false;
                    }
                }
                updateLabelPosition(`label_${mesh.uuid}`, mesh, layoutParams.plate_x / 2 + 30, 0);
            });
            const p = currentStepId.split("-");
            if (p.length > 2) {
                const idx = parseInt(p[2]);
                if (p.length > 3 && p[3].startsWith("grommet")) {
                    if (parts["stack"][idx]) {
                        updateLabelPosition(`label_grommets_${idx}`, parts["stack"][idx], layoutParams.plate_x / 2 + 30, 0);
                    }
                }
            }
        }
    }

    controls.update();
    renderer.render(scene, camera);
}
