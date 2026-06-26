
    // ── Tooltip logic ──────────────────────────────────────────────────────────
    const bubble = document.getElementById('tooltip-bubble');
    let hideTimer = null;

    document.querySelectorAll('.info-badge[data-tip]').forEach(badge => {
        badge.addEventListener('mouseenter', (e) => {
            clearTimeout(hideTimer);
            bubble.textContent = badge.dataset.tip;
            bubble.classList.add('visible');
            positionBubble(e);
        });
        badge.addEventListener('mousemove', positionBubble);
        badge.addEventListener('mouseleave', () => {
            hideTimer = setTimeout(() => bubble.classList.remove('visible'), 80);
        });
    });

    function positionBubble(e) {
        const GAP = 10;
        const bw = 240, bh = 80; // approx bubble size
        let x = e.clientX + GAP;
        let y = e.clientY + GAP;
        // Keep inside viewport
        if (x + bw > window.innerWidth)  x = e.clientX - bw - GAP;
        if (y + bh > window.innerHeight) y = e.clientY - bh - GAP;
        bubble.style.left = x + 'px';
        bubble.style.top  = y + 'px';
    }

    function applyPreset(num) {
        const presets = {
            1: { plate_x: 200, plate_y: 200, use_hose_barbs: false },
            2: { plate_x: 150, plate_y: 150, use_hose_barbs: true, bolts_per_side: 2, liquid_port_diameter: 8.0, grommet_outer_diameter: 14.0 },
            3: { plate_x: 250, plate_y: 250, use_hose_barbs: false, bolts_per_side: 4, liquid_port_diameter: 12.0, grommet_outer_diameter: 20.0 }
        };
        document.getElementById('json-input').value = JSON.stringify(presets[num], null, 4);
        document.getElementById('apply-json-btn').click();
    }

    // ── JSON Import/Export Logic ───────────────────────────────────────────────
    document.getElementById('toggle-json-btn').addEventListener('click', () => {
        const section = document.getElementById('json-import-section');
        section.style.display = section.style.display === 'none' ? 'block' : 'none';
    });

    document.getElementById('apply-json-btn').addEventListener('click', () => {
        const jsonText = document.getElementById('json-input').value;
        if (!jsonText.trim()) return;
        try {
            const data = JSON.parse(jsonText);
            for (const [key, value] of Object.entries(data)) {
                const el = document.getElementById(key);
                if (el) {
                    if (el.type === 'checkbox') {
                        el.checked = value;
                        el.dispatchEvent(new Event('change'));
                    } else {
                        el.value = value;
                        el.dispatchEvent(new Event('change'));
                    }
                }
            }
            document.getElementById('generate-btn').click();
        } catch (e) {
            alert("Invalid JSON format. Please ensure it is properly formatted.");
            console.error(e);
        }
    });

    document.getElementById('export-json-btn').addEventListener('click', () => {
        const inputs = document.querySelectorAll('#param-form input, #param-form select');
        const payload = {};
        inputs.forEach(input => {
            if(input.id === 'explode-slider') return;
            if(input.type === 'checkbox') payload[input.id] = input.checked;
            else if(input.type === 'number') payload[input.id] = parseFloat(input.value);
            else payload[input.id] = input.value;
        });
        const jsonStr = JSON.stringify(payload, null, 4);
        document.getElementById('json-input').value = jsonStr;
        navigator.clipboard.writeText(jsonStr).then(() => {
            const btn = document.getElementById('export-json-btn');
            const originalText = btn.innerText;
            btn.innerText = "Copied!";
            btn.style.background = "var(--accent-green)";
            setTimeout(() => { btn.innerText = originalText; btn.style.background = "#555"; }, 2000);
        }).catch(err => console.error('Failed to copy: ', err));
    });

    // ── UI Toggle Logic ────────────────────────────────────────────────────────
    document.getElementById('use_hose_barbs').addEventListener('change', (e) => {
        document.getElementById('barb-options').style.display = e.target.checked ? 'block' : 'none';
    });

    document.getElementById('manifold_type').addEventListener('change', (e) => {
        document.getElementById('serpentine-options').style.display = e.target.value === 'serpentine' ? 'block' : 'none';
        document.getElementById('tiled-options').style.display = e.target.value === 'tiled' ? 'block' : 'none';
    });

    // ── Three.js Setup ─────────────────────────────────────────────────────────
    const scene = new THREE.Scene();
    scene.add(new THREE.AmbientLight(0xffffff, 0.6));
    const dirLight = new THREE.DirectionalLight(0xffffff, 0.8);
    dirLight.position.set(100, -100, 200);
    scene.add(dirLight);

    const camera = new THREE.PerspectiveCamera(60, (window.innerWidth - 380) / window.innerHeight, 0.1, 2000);
    camera.position.set(-300, -300, 400);
    camera.up.set(0, 0, 1);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(window.innerWidth - 380, window.innerHeight);
    document.getElementById('viewer').style.position = 'relative'; // Ensure relative for absolute labels
    document.getElementById('viewer').appendChild(renderer.domElement);
    
    // Labels container
    const labelsContainer = document.createElement('div');
    labelsContainer.id = 'labels-container';
    labelsContainer.style.position = 'absolute';
    labelsContainer.style.top = '0';
    labelsContainer.style.left = '0';
    labelsContainer.style.width = '100%';
    labelsContainer.style.height = '100%';
    labelsContainer.style.pointerEvents = 'none';
    labelsContainer.style.overflow = 'hidden';
    document.getElementById('viewer').appendChild(labelsContainer);

    const controls = new THREE.OrbitControls(camera, renderer.domElement);

    window.addEventListener('resize', () => {
        camera.aspect = (window.innerWidth - 380) / window.innerHeight;
        camera.updateProjectionMatrix();
        renderer.setSize(window.innerWidth - 380, window.innerHeight);
    });

    let highlightedTag = null;

    function animate() {
        requestAnimationFrame(animate);
        controls.update();

        // Highlight logic
        const time = Date.now() * 0.005;
        const pulse = (Math.sin(time) + 1) / 2; // 0 to 1
        
        wireframeGroup.traverse(child => {
            if (child.isLine || child.isLineSegments) {
                if (highlightedTag && matchesTag(child.userData.tag, highlightedTag)) {
                    child.material.color.setHex(0xffffff); // Glow white
                    child.material.opacity = 0.4 + pulse * 0.6;
                    child.material.transparent = true;
                } else {
                    child.material.color.setHex(child.userData.originalColor || 0xffffff);
                    child.material.opacity = 1.0;
                    child.material.transparent = false;
                }
            }
        });
        
        // Label logic
        const sliderVal = parseFloat(document.getElementById('explode-slider')?.value) || 0;
        wireframes.forEach((wf) => {
            if (!wf.userData.labelDiv) {
                const div = document.createElement('div');
                div.style.position = 'absolute';
                div.style.color = wf.userData.colorHex;
                div.style.fontWeight = 'bold';
                div.style.textShadow = '1px 1px 2px black';
                div.style.fontFamily = 'sans-serif';
                div.style.fontSize = '12px';
                div.innerText = wf.userData.name;
                document.getElementById('labels-container').appendChild(div);
                wf.userData.labelDiv = div;
            }
            if (sliderVal < 5) {
                wf.userData.labelDiv.style.display = 'none';
            } else {
                wf.userData.labelDiv.style.display = 'block';
                // Project to screen using plate_x max corner
                const vec = new THREE.Vector3(wf.userData.layout.plate_x/2 + 20, 0, 0); 
                vec.applyMatrix4(wf.matrixWorld);
                vec.project(camera);
                const cw = renderer.domElement.clientWidth;
                const ch = renderer.domElement.clientHeight;
                const x = (vec.x * 0.5 + 0.5) * cw;
                const y = (vec.y * -0.5 + 0.5) * ch;
                // Only show if it's on screen
                if (vec.z < 1 && x > 0 && x < cw && y > 0 && y < ch) {
                    wf.userData.labelDiv.style.left = x + 'px';
                    wf.userData.labelDiv.style.top = y + 'px';
                } else {
                    wf.userData.labelDiv.style.display = 'none';
                }
            }
        });

        renderer.render(scene, camera);
    }
    
    function matchesTag(tag, inputId) {
        if (!tag || !inputId) return false;
        if (tag === 'plate' && (inputId === 'plate_x' || inputId === 'plate_y')) return true;
        if (tag === 'bolts' && (inputId === 'bolt_diameter' || inputId === 'bolts_per_side')) return true;
        if (tag === 'ports' && (inputId === 'liquid_port_diameter' || inputId === 'port_inset_ratio' || inputId === 'grommet_outer_diameter')) return true;
        if (tag === 'electrode' && (inputId === 'electrode_x' || inputId === 'electrode_y')) return true;
        if (tag === 'fingers' && (inputId.includes('rib') || inputId.includes('dist') || inputId.includes('serpentine') || inputId.includes('tiled'))) return true;
        if (tag === 'trunks' && inputId.includes('manifold')) return true;
        return false;
    }
    
    animate();

    const assemblySequence = [
        { id: 'ep_1',  file: 'end_plate.stl',   name: 'End Plate (Bottom)', colorHex: '#757575', colorNum: 0x757575 },
        { id: 'ecc_1', file: 'endplate_cc.stl',  name: 'Endplate CC',        colorHex: '#D4AF37', colorNum: 0xD4AF37 },
        { id: 'g_1',   file: 'gasket.stl',       name: 'Gasket',             colorHex: '#23B14D', colorNum: 0x23B14D },
        { id: 'ff_1',  file: 'flow_frame.stl',   name: 'Flow Frame (Anode)', colorHex: '#E0E0E0', colorNum: 0xE0E0E0 },
        { id: 'g_2',   file: 'gasket.stl',       name: 'Gasket',             colorHex: '#23B14D', colorNum: 0x23B14D },
        { id: 'g_3',   file: 'gasket.stl',       name: 'Gasket',             colorHex: '#23B14D', colorNum: 0x23B14D },
        { id: 'ff_2',  file: 'flow_frame.stl',   name: 'Flow Frame (Cathode)', colorHex: '#E0E0E0', colorNum: 0xE0E0E0 },
        { id: 'g_4',   file: 'gasket.stl',       name: 'Gasket',             colorHex: '#23B14D', colorNum: 0x23B14D },
        { id: 'bp_1',  file: 'bipolar_cc.stl',   name: 'Bipolar Plate',      colorHex: '#222222', colorNum: 0x222222 },
        { id: 'g_5',   file: 'gasket.stl',       name: 'Gasket',             colorHex: '#23B14D', colorNum: 0x23B14D },
        { id: 'ff_3',  file: 'flow_frame.stl',   name: 'Flow Frame (Anode)', colorHex: '#E0E0E0', colorNum: 0xE0E0E0 },
        { id: 'g_6',   file: 'gasket.stl',       name: 'Gasket',             colorHex: '#23B14D', colorNum: 0x23B14D },
        { id: 'g_7',   file: 'gasket.stl',       name: 'Gasket',             colorHex: '#23B14D', colorNum: 0x23B14D },
        { id: 'ff_4',  file: 'flow_frame.stl',   name: 'Flow Frame (Cathode)', colorHex: '#E0E0E0', colorNum: 0xE0E0E0 },
        { id: 'ecc_2', file: 'endplate_cc.stl',  name: 'Endplate CC',        colorHex: '#D4AF37', colorNum: 0xD4AF37 },
        { id: 'ep_2',  file: 'end_plate.stl',    name: 'End Plate (Top)',    colorHex: '#757575', colorNum: 0x757575 }
    ];

    let loadedMeshes = [];
    let currentSession = null;
    let wireframes = [];
    const wireframeGroup = new THREE.Group();
    scene.add(wireframeGroup);

    function getPayload() {
        const inputs = document.querySelectorAll('#param-form input, #param-form select');
        const payload = {};
        inputs.forEach(input => {
            if(input.id === 'explode-slider') return;
            if(input.type === 'checkbox') payload[input.id] = input.checked;
            else if(input.type === 'number') payload[input.id] = parseFloat(input.value);
            else payload[input.id] = input.value;
        });
        return payload;
    }

    function shiftPt(x, y, layout) { return [x - layout.plate_x/2, y - layout.plate_y/2]; }
    
    function drawRect(cx, cy, w, h, color, layout, tag="") {
        const geo = new THREE.EdgesGeometry(new THREE.PlaneGeometry(w, h));
        const mat = new THREE.LineBasicMaterial({ color: color });
        const mesh = new THREE.LineSegments(geo, mat);
        const [sx, sy] = shiftPt(cx, cy, layout);
        mesh.position.set(sx, sy, 0);
        mesh.userData = { tag, originalColor: color };
        return mesh;
    }

    function drawCircle(cx, cy, r, color, layout, tag="") {
        const curve = new THREE.EllipseCurve(0,0, r, r, 0, 2*Math.PI, false, 0);
        const pts = curve.getPoints(32);
        const geo = new THREE.BufferGeometry().setFromPoints(pts);
        const mat = new THREE.LineBasicMaterial({ color: color });
        const mesh = new THREE.Line(geo, mat);
        const [sx, sy] = shiftPt(cx, cy, layout);
        mesh.position.set(sx, sy, 0);
        mesh.userData = { tag, originalColor: color };
        return mesh;
    }

    function drawPolygon(points, color, layout, closed=true, tag="") {
        const pts = points.map(p => {
            const [sx, sy] = shiftPt(p[0], p[1], layout);
            return new THREE.Vector3(sx, sy, 0);
        });
        if (closed && pts.length > 0) pts.push(pts[0]);
        const geo = new THREE.BufferGeometry().setFromPoints(pts);
        const mat = new THREE.LineBasicMaterial({ color: color });
        const mesh = new THREE.Line(geo, mat);
        mesh.userData = { tag, originalColor: color };
        return mesh;
    }

    async function updateWireframe() {
        try {
            const payload = getPayload();
            const res = await fetch('/wireframe', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)});
            if (!res.ok) return;
            const layout = await res.json();
            
            while(wireframeGroup.children.length > 0) wireframeGroup.remove(wireframeGroup.children[0]);
            wireframes = [];
            
            const endplate_z = parseFloat(document.getElementById('endplate_z').value) || 12.0;
            const plate_z_flow = parseFloat(document.getElementById('plate_z_flow').value) || 1.0;
            const thick = {
                'ep_1': endplate_z, 'ecc_1': 2.0, 'g_1': 1.0, 'ff_1': plate_z_flow,
                'g_2': 1.0, 'g_3': 1.0, 'ff_2': plate_z_flow, 'g_4': 1.0,
                'bp_1': 3.0, 'g_5': 1.0, 'ff_3': plate_z_flow, 'g_6': 1.0,
                'g_7': 1.0, 'ff_4': plate_z_flow, 'ecc_2': 2.0, 'ep_2': endplate_z
            };
            
            let currentZ = 0;
            const sliderVal = parseFloat(document.getElementById('explode-slider').value) || 0;
            
            assemblySequence.forEach((partInfo, index) => {
                const t = thick[partInfo.id];
                currentZ += t / 2;
                const baseZ = currentZ;
                currentZ += t / 2;
                
                const layerGroup = new THREE.Group();
                layerGroup.userData.baseZ = baseZ;
                layerGroup.userData.name = partInfo.name;
                layerGroup.userData.colorHex = partInfo.colorHex;
                layerGroup.userData.layout = layout; // Stored for projection
                layerGroup.position.z = baseZ + (index * sliderVal);
                
                layerGroup.add(drawRect(layout.plate_x/2, layout.plate_y/2, layout.plate_x, layout.plate_y, partInfo.colorNum, layout, 'plate'));
                layout.bolts.forEach(b => layerGroup.add(drawCircle(b[0], b[1], layout.bolt_dia/2, partInfo.colorNum, layout, 'bolts')));
                
                if (partInfo.id.startsWith('ff')) {
                    layout.ports.forEach(p => layerGroup.add(drawCircle(p[0], p[1], layout.port_dia/2, 0xff5555, layout, 'ports')));
                    const e = layout.electrode;
                    layerGroup.add(drawRect(e.cx, e.cy, e.w, e.h, 0x55ff55, layout, 'electrode'));
                    layout.fingers.forEach(f => {
                        if(f.type === 'rectangle' || f.type === 'clip_rect') layerGroup.add(drawRect(f.cx, f.cy, f.w, f.h, 0xffff55, layout, 'fingers'));
                        else if(f.type === 'polygon') layerGroup.add(drawPolygon(f.points, 0xffff55, layout, true, 'fingers'));
                        else if(f.type === 'circle') layerGroup.add(drawCircle(f.cx, f.cy, f.r, 0xffff55, layout, 'fingers'));
                    });
                    layout.trunks.forEach(t => layerGroup.add(drawPolygon(t.points, 0x55ffff, layout, false, 'trunks')));
                    if (partInfo.id === 'ff_2' || partInfo.id === 'ff_4') layerGroup.scale.y = -1;
                } else if (partInfo.id.startsWith('ep')) {
                    layout.ports.forEach(p => layerGroup.add(drawCircle(p[0], p[1], layout.port_dia/2, partInfo.colorNum, layout, 'ports')));
                } else if (partInfo.id.startsWith('g')) {
                    const e = layout.electrode;
                    layerGroup.add(drawRect(e.cx, e.cy, e.w, e.h, partInfo.colorNum, layout, 'electrode'));
                }
                
                if (partInfo.id.startsWith('ecc')) {
                    // Do NOT shift wireframe layerGroup.position.x = tabLength / 2
                    // Wireframe logic accurately draws the plate bounds directly from 0 to plate_x.
                    // The STL shifting is only needed because of its specific bounding box behavior which wireframes don't replicate.
                    if (partInfo.id === 'ecc_2') layerGroup.scale.y = -1;
                }
                
                if (partInfo.id === 'ep_1') layerGroup.rotation.x = Math.PI;

                wireframeGroup.add(layerGroup);
                wireframes.push(layerGroup);
            });
        } catch (e) {
            console.error(e);
        }
    }

    let wfTimeout;
    document.querySelectorAll('#param-form input, #param-form select').forEach(el => {
        if (el.id === 'explode-slider') return;
        
        el.addEventListener('mouseenter', () => highlightedTag = el.id);
        el.addEventListener('mouseleave', () => highlightedTag = document.activeElement && document.activeElement.closest('#param-form') ? document.activeElement.id : null);
        el.addEventListener('focus', () => highlightedTag = el.id);
        el.addEventListener('blur', () => highlightedTag = null);

        el.addEventListener('input', () => {
            clearTimeout(wfTimeout);
            wfTimeout = setTimeout(updateWireframe, 150);
        });
    });
    
    // Initial draw
    updateWireframe();

    document.getElementById('param-form').addEventListener('submit', async (e) => {
        e.preventDefault();
        document.getElementById('loading').style.display = 'block';
        document.getElementById('generate-btn').disabled = true;

        const payload = getPayload();

        try {
            const res = await fetch('/generate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload)
            });
            const data = await res.json();
            if(data.status === 'success') {
                currentSession = data.session_id;
                document.getElementById('parts-list').style.display = 'block';
                document.getElementById('explode-slider').value = 0;
                document.getElementById('explode-val').innerText = '0';
                buildUI();
                await loadAssembly();
            }
        } catch (err) {
            alert("Error generating geometry. Check console.");
            console.error(err);
        } finally {
            document.getElementById('loading').style.display = 'none';
            document.getElementById('generate-btn').disabled = false;
        }
    });

    function buildUI() {
        const container = document.getElementById('checkbox-container');
        container.innerHTML = '';
        
        const toggleAllLabel = document.createElement('label');
        toggleAllLabel.className = 'part-checkbox';
        toggleAllLabel.style.color = '#ffffff';
        toggleAllLabel.style.fontWeight = 'bold';
        toggleAllLabel.style.borderBottom = '1px solid #444';
        toggleAllLabel.style.paddingBottom = '10px';
        toggleAllLabel.style.marginBottom = '10px';
        toggleAllLabel.style.display = 'block';
        toggleAllLabel.innerHTML = `<input type="checkbox" id="toggle-all-3d" checked> Toggle All 3D Parts`;
        toggleAllLabel.querySelector('input').addEventListener('change', (e) => {
            const checked = e.target.checked;
            loadedMeshes.forEach(mesh => mesh.visible = checked);
            document.querySelectorAll('.individual-part-checkbox').forEach(cb => cb.checked = checked);
        });
        container.appendChild(toggleAllLabel);

        assemblySequence.forEach((part, index) => {
            const label = document.createElement('label');
            label.className = 'part-checkbox';
            label.style.color = part.colorHex;
            label.style.display = 'block';
            label.innerHTML = `<input type="checkbox" class="individual-part-checkbox" value="${index}" checked>${part.name}`;
            label.querySelector('input').addEventListener('change', (e) => {
                if(loadedMeshes[index]) loadedMeshes[index].visible = e.target.checked;
            });
            container.appendChild(label);
        });
    }

    async function loadAssembly() {
        loadedMeshes.forEach(mesh => scene.remove(mesh));
        loadedMeshes = [];

        const loader = new THREE.STLLoader();
        const geometryCache = {};

        const loadGeom = (filename) => new Promise((resolve) => {
            if(geometryCache[filename]) { resolve(geometryCache[filename]); return; }
            loader.load(`/download/${currentSession}/${filename}`, (geometry) => {
                geometry.center();
                geometryCache[filename] = geometry;
                resolve(geometry);
            });
        });

        const tabLength = parseFloat(document.getElementById('current_collector_tab_length').value) || 50.0;
        const endplate_z = parseFloat(document.getElementById('endplate_z').value);
        const plate_z_flow = parseFloat(document.getElementById('plate_z_flow').value);

        const thick = {
            'ep_1': endplate_z, 'ecc_1': 2.0, 'g_1': 1.0, 'ff_1': plate_z_flow,
            'g_2': 1.0, 'g_3': 1.0, 'ff_2': plate_z_flow, 'g_4': 1.0,
            'bp_1': 3.0, 'g_5': 1.0, 'ff_3': plate_z_flow, 'g_6': 1.0,
            'g_7': 1.0, 'ff_4': plate_z_flow, 'ecc_2': 2.0, 'ep_2': endplate_z
        };

        let currentZ = 0;

        for (let i = 0; i < assemblySequence.length; i++) {
            const partInfo = assemblySequence[i];
            const geometry = await loadGeom(partInfo.file);
            const isFlowFrame = partInfo.id.startsWith('ff');
            const material = new THREE.MeshPhysicalMaterial({
                color: partInfo.colorNum,
                metalness: 0.1,
                roughness: isFlowFrame ? 0.2 : 0.6,
                side: THREE.DoubleSide,
                transparent: isFlowFrame,
                transmission: isFlowFrame ? 0.85 : 0.0,
                opacity: 1.0,
                depthWrite: !isFlowFrame
            });
            const mesh = new THREE.Mesh(geometry, material);
            if (partInfo.id === 'ecc_2' || partInfo.id === 'ff_2' || partInfo.id === 'ff_4') mesh.scale.y = -1;
            if (partInfo.id === 'ecc_1' || partInfo.id === 'ecc_2') mesh.position.x = (tabLength / 2);
            if (partInfo.id === 'ep_1') mesh.rotation.x = Math.PI;
            
            const t = thick[partInfo.id];
            currentZ += t / 2;
            mesh.userData.baseZ = currentZ;
            mesh.position.z = mesh.userData.baseZ;
            currentZ += t / 2;
            
            scene.add(mesh);
            loadedMeshes.push(mesh);

            if (['ecc_1', 'ecc_2', 'bp_1'].includes(partInfo.id)) {
                const grommetGeom = await loadGeom('grommet.stl');
                const px = parseFloat(document.getElementById('plate_x').value);
                const py = parseFloat(document.getElementById('plate_y').value);
                const inset = parseFloat(document.getElementById('port_inset_ratio').value);
                const dx = px * (0.5 - inset);
                const dy = py * (0.5 - inset);
                
                let cx = 0;
                if (partInfo.id === 'ecc_1' || partInfo.id === 'ecc_2') {
                    cx = -tabLength / 2;
                }
                
                const gMat = new THREE.MeshPhysicalMaterial({
                    color: 0x9c27b0,
                    metalness: 0.1,
                    roughness: 0.8,
                    side: THREE.DoubleSide
                });
                
                const positions = [
                    [cx + dx, dy], [cx - dx, dy],
                    [cx + dx, -dy], [cx - dx, -dy]
                ];
                
                const gScaleZ = t / plate_z_flow;

                positions.forEach(pos => {
                    const gMesh = new THREE.Mesh(grommetGeom, gMat);
                    gMesh.position.set(pos[0], pos[1], 0);
                    gMesh.scale.z = gScaleZ;
                    mesh.add(gMesh);
                });
            }
        }
        controls.target.set(0, 0, currentZ / 2);
        
        // Ensure visibility state matches toggle all
        const toggleAll = document.getElementById('toggle-all-3d');
        if (toggleAll) {
            loadedMeshes.forEach(mesh => mesh.visible = toggleAll.checked);
        }
    }

    document.getElementById('explode-slider').addEventListener('input', (e) => {
        const val = parseFloat(e.target.value);
        document.getElementById('explode-val').innerText = val.toFixed(1);
        loadedMeshes.forEach((mesh, index) => {
            mesh.position.z = mesh.userData.baseZ + (index * val);
        });
        wireframes.forEach((wf, index) => {
            wf.position.z = wf.userData.baseZ + (index * val);
        });
    });

    document.getElementById('download-btn').addEventListener('click', () => {
        if (currentSession) window.location.href = `/download-zip/${currentSession}`;
        else alert("Please generate an assembly first.");
    });
