// 3D stack view (three.js). Before generation it shows every layer as a
// wireframe built from the /wireframe layout; after generation it loads the real
// STL parts. The build guide drives the same scene one layer at a time.

import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { STLLoader } from 'three/addons/loaders/STLLoader.js';
import { assemblySequence, nominalThickness } from './assembly.js';
import { fileURL } from './api.js';

const LINE_COLORS = {
    end_plate: 0x8a96a6,
    endplate_cc: 0xc98a55,
    bipolar_cc: 0xa3a9b0,
    gasket: 0x6b7280,
    flow_frame: 0xc9ccd1,
    flow_frame_middle: 0x6fc7bc,
    flow_frame_diluate: 0xa9d08a,
    separator: 0xcfc59a,
    separator_aem: 0xa78bca,
    separator_cem: 0xe3a564,
};
const STREAM = { channel: 0x5b95f5, middle: 0x2bb3a3, diluate: 0x8cc152, port: 0x7c8794, ortho: 0x2bb3a3 };
const HIGHLIGHT = new THREE.Color(0x4cd07a);

const MATERIALS = {
    end_plate: { color: 0x4f5864, roughness: 0.55, metalness: 0.35 },
    endplate_cc: { color: 0xb87333, roughness: 0.35, metalness: 0.75 },
    bipolar_cc: { color: 0x6e737a, roughness: 0.55, metalness: 0.3 },
    gasket: { color: 0x2b2e33, roughness: 0.9, metalness: 0.0 },
    flow_frame: { color: 0xd3d6da, roughness: 0.5, metalness: 0.05 },
    flow_frame_middle: { color: 0x7fcfc4, roughness: 0.5, metalness: 0.05 },
    flow_frame_diluate: { color: 0xb5d99a, roughness: 0.5, metalness: 0.05 },
    separator: { color: 0xd8cf9f, roughness: 0.7, metalness: 0.0, transparent: true, opacity: 0.9 },
    separator_aem: { color: 0xa78bca, roughness: 0.7, metalness: 0.0, transparent: true, opacity: 0.9 },
    separator_cem: { color: 0xe3a564, roughness: 0.7, metalness: 0.0, transparent: true, opacity: 0.9 },
    grommet: { color: 0x9b8fb0, roughness: 0.8, metalness: 0.0 },
    hardware: { color: 0xc4c8ce, roughness: 0.35, metalness: 0.25 },
};

function material(kind) {
    return new THREE.MeshStandardMaterial({ side: THREE.DoubleSide, ...MATERIALS[kind] });
}

export class StackView {
    constructor(container) {
        this.container = container;
        this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        this.renderer.outputColorSpace = THREE.SRGBColorSpace;
        container.appendChild(this.renderer.domElement);
        this.renderer.domElement.setAttribute('aria-label', '3D view of the cell stack. Drag to orbit, scroll to zoom.');
        this.renderer.domElement.setAttribute('role', 'img');

        this.scene = new THREE.Scene();
        this.camera = new THREE.PerspectiveCamera(38, 1, 1, 20000);
        this.camera.up.set(0, 0, 1);
        this.controls = new OrbitControls(this.camera, this.renderer.domElement);
        this.controls.enableDamping = true;
        this.controls.dampingFactor = 0.12;

        this.scene.add(new THREE.HemisphereLight(0xf2f5ff, 0x1a1c22, 1.25));
        const key = new THREE.DirectionalLight(0xffffff, 2.0);
        key.position.set(-300, -420, 700);
        this.scene.add(key);
        const rim = new THREE.DirectionalLight(0x9fb8ff, 0.7);
        rim.position.set(400, 300, 200);
        this.scene.add(rim);

        this.wireRoot = new THREE.Group();
        this.solidRoot = new THREE.Group();
        this.hardwareRoot = new THREE.Group();
        this.scene.add(this.wireRoot, this.solidRoot, this.hardwareRoot);

        this.mode = 'wire';
        this.explode = 0;
        this.highlightTags = new Set();
        this.layers = [];      // wireframe layer groups
        this.meshes = [];      // solid meshes, one per assembly layer
        this.hiddenKinds = new Set();
        this.build = null;     // build-guide state, or null
        this.fitKey = '';
        this.stackHeight = 0;
        this.active = false;
        this.loader = new STLLoader();

        this.resizeObserver = new ResizeObserver(() => this.resize());
        this.resizeObserver.observe(container);
        this.resize();
        this.tick = this.tick.bind(this);
    }

    setActive(active) {
        if (active === this.active) return;
        this.active = active;
        if (active) { this.resize(); requestAnimationFrame(this.tick); }
    }

    resize() {
        const w = this.container.clientWidth || 1;
        const h = this.container.clientHeight || 1;
        this.renderer.setSize(w, h, false);
        this.camera.aspect = w / h;
        this.camera.updateProjectionMatrix();
    }

    /** Frame a stack `size` mm across and `height` mm tall (unexploded); the
     *  current explode spacing across `layers` is added to the height. */
    fit(size, height, layers, force = false) {
        const tall = height + Math.max(0, layers - 1) * this.explode;
        const key = `${Math.round(size / 10)}:${Math.round(tall / 10)}`;
        if (!force && key === this.fitKey) return;
        this.fitKey = key;
        const s = Math.max(size, 40);
        // Bounding sphere of the stack, viewed from a three-quarter angle.
        const radius = Math.hypot(s / 2, s / 2, tall / 2);
        const fov = THREE.MathUtils.degToRad(this.camera.fov);
        const aspect = Math.min(this.camera.aspect || 1, 1);
        const dist = (radius / Math.sin(fov / 2)) / Math.max(aspect, 0.6) * 1.05;
        const dir = new THREE.Vector3(-0.5, -0.78, 0.42).normalize();
        this.controls.target.set(0, 0, tall / 2);
        this.camera.position.copy(dir.multiplyScalar(dist)).add(this.controls.target);
        this.camera.near = Math.max(0.5, dist / 200);
        this.camera.far = dist * 20;
        this.camera.updateProjectionMatrix();
        this.controls.update();
    }

    setMode(mode) {
        this.mode = mode;
        this.wireRoot.visible = mode === 'wire';
        this.solidRoot.visible = mode === 'solid';
        this.hardwareRoot.visible = mode === 'solid' && Boolean(this.build?.bolts || this.showBolts);
    }

    setExplode(mm) {
        this.explode = mm;
        this.applyPositions(true);
    }

    setHighlight(tags) {
        this.highlightTags = new Set(tags || []);
    }

    // ── Wireframe layers ────────────────────────────────────────────────────

    setWireframe(layout, values) {
        this.disposeGroup(this.wireRoot);
        this.layers = [];
        const seq = assemblySequence(values);
        const px = layout.plate_x;
        const py = layout.plate_y;
        const shift = (x, y) => [x - px / 2, y - py / 2];
        const ortho = layout.orthogonal_ports || [];
        const isOrtho = (p) => ortho.some((o) => Math.hypot(o[0] - p[0], o[1] - p[1]) < 0.1);

        const line = (points, color, tag, closed = true) => {
            const pts = points.map(([x, y]) => new THREE.Vector3(...shift(x, y), 0));
            if (closed) pts.push(pts[0].clone());
            const obj = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color, transparent: true }));
            obj.userData = { tag, color: new THREE.Color(color) };
            return obj;
        };
        const rect = (cx, cy, w, hgt, color, tag) =>
            line([[cx - w / 2, cy - hgt / 2], [cx + w / 2, cy - hgt / 2], [cx + w / 2, cy + hgt / 2], [cx - w / 2, cy + hgt / 2]], color, tag);
        const circle = (cx, cy, r, color, tag) => {
            const pts = [];
            for (let i = 0; i < 40; i++) pts.push([cx + r * Math.cos((i / 40) * Math.PI * 2), cy + r * Math.sin((i / 40) * Math.PI * 2)]);
            return line(pts, color, tag);
        };
        const shapes = (group, list, color) => {
            const draw = (f) => {
                if (f.type === 'rectangle') group.add(rect(f.cx, f.cy, f.w, f.h, color, 'fingers'));
                else if (f.type === 'polygon') group.add(line(f.points, color, 'fingers'));
                else if (f.type === 'circle') group.add(circle(f.cx, f.cy, f.r, color, 'fingers'));
                else if (f.type === 'clip_rect' && f.shapes) f.shapes.forEach(draw);
            };
            (list || []).forEach(draw);
        };

        let z = 0;
        seq.forEach((item, index) => {
            const t = nominalThickness(item.kind, values) || 1;
            const group = new THREE.Group();
            const color = LINE_COLORS[item.kind] ?? 0xffffff;
            const k = item.kind;
            const cx = px / 2;
            const cy = py / 2;
            let ox = 0;
            let oy = 0;
            if (k === 'end_plate') { ox = layout.ep_offset_x; oy = layout.ep_offset_y; }
            if (k === 'gasket') { ox = layout.g_offset_x; oy = layout.g_offset_y; }
            if (k === 'endplate_cc' || k === 'bipolar_cc' || k.startsWith('separator')) { ox = layout.cc_offset_x; oy = layout.cc_offset_y; }
            group.add(rect(cx, cy, px + ox, py + oy, color, 'plate'));
            layout.bolts.forEach(([bx, by]) => group.add(circle(bx, by, layout.bolt_dia / 2, color, 'bolts')));
            const portDia = (k === 'endplate_cc' || k === 'bipolar_cc') ? layout.cc_port_dia : layout.port_dia;
            layout.ports.forEach((p) => group.add(circle(p[0], p[1], portDia / 2, isOrtho(p) ? STREAM.ortho : color, 'ports')));

            const e = layout.electrode;
            if (k === 'flow_frame') {
                group.add(rect(e.cx, e.cy, e.w, e.h, color, 'electrode'));
                shapes(group, layout.fingers, STREAM.channel);
                (layout.trunks || []).forEach((tr) => group.add(line(tr.points, STREAM.channel, 'trunks', false)));
            } else if (k === 'flow_frame_middle' || k === 'flow_frame_diluate') {
                const dil = k === 'flow_frame_diluate';
                group.add(rect(e.cx, e.cy, e.w, e.h, color, 'electrode'));
                const c = dil ? STREAM.diluate : STREAM.middle;
                shapes(group, dil ? (layout.fingers_diluate || layout.fingers_middle) : layout.fingers_middle, c);
                ((dil ? layout.trunks_diluate : layout.trunks_middle) || layout.trunks_middle || []).forEach((tr) => group.add(line(tr.points, c, 'trunks', false)));
            } else if (k === 'gasket') {
                group.add(rect(e.cx, e.cy, e.w, e.h, color, 'electrode'));
            } else if (k === 'endplate_cc' && layout.cc_tab_length > 0) {
                const x0 = px + layout.cc_offset_x / 2;
                group.add(rect(x0 + layout.cc_tab_length / 2, py / 2 + layout.cc_tab_offset_y, layout.cc_tab_length, layout.cc_tab_width, color, 'tab'));
            }

            if (item.flipY) group.scale.y = -1;
            if (item.flipX) group.scale.x = -1;
            if (item.rotX) group.rotation.x = Math.PI;
            group.userData = { baseZ: z + t / 2, index };
            z += t;
            this.wireRoot.add(group);
            this.layers.push(group);
        });
        this.stackHeight = z;
        this.applyPositions(true);
        this.fit(Math.max(px + layout.ep_offset_x, py + layout.ep_offset_y), z, seq.length);
    }

    // ── Solid parts ─────────────────────────────────────────────────────────

    async loadSolids(sessionId, values, layout) {
        this.disposeGroup(this.solidRoot);
        this.disposeGroup(this.hardwareRoot);
        this.meshes = [];
        const seq = assemblySequence(values);
        const px = layout.plate_x;
        const py = layout.plate_y;

        const files = [...new Set([...seq.map((s) => s.file), 'grommet.stl'])];
        const geoms = {};
        await Promise.all(files.map(async (file) => {
            const geom = await this.loader.loadAsync(fileURL(sessionId, file));
            geom.computeBoundingBox();
            const bb = geom.boundingBox;
            if (file === 'grommet.stl') {
                geom.translate(-(bb.min.x + bb.max.x) / 2, -(bb.min.y + bb.max.y) / 2, -bb.min.z);
            } else {
                geom.translate(-px / 2, -py / 2, -bb.min.z);
            }
            geom.computeVertexNormals();
            geom.computeBoundingBox();
            geoms[file] = geom;
        }));

        const grommetGeom = geoms['grommet.stl'];
        const grommetH = grommetGeom.boundingBox.max.z - grommetGeom.boundingBox.min.z || 1;
        let z = 0;
        for (const item of seq) {
            const geom = geoms[item.file];
            const bbH = geom.boundingBox.max.z - geom.boundingBox.min.z;
            const t = item.kind === 'end_plate' ? values.endplate_z : bbH;
            const mesh = new THREE.Mesh(geom, material(item.kind));
            if (item.flipY) mesh.scale.y = -1;
            if (item.flipX) mesh.scale.x = -1;
            let baseZ = z;
            if (item.rotX) { mesh.rotation.x = Math.PI; baseZ = z + t; }
            mesh.userData = { baseZ, index: item.index, kind: item.kind, thickness: t, grommets: [] };

            if (item.grommets) {
                for (const [gx, gy] of layout.ports) {
                    const g = new THREE.Mesh(grommetGeom, material('grommet'));
                    g.position.set(gx - px / 2, gy - py / 2, 0);
                    g.scale.z = t / grommetH;
                    g.userData.isGrommet = true;
                    mesh.add(g);
                    mesh.userData.grommets.push(g);
                }
            }
            this.solidRoot.add(mesh);
            this.meshes.push(mesh);
            z += t;
        }
        this.stackHeight = z;
        this.buildHardware(layout, values, z);
        this.applyPositions(true);
        this.applyVisibility();
        this.fit(Math.max(px + layout.ep_offset_x, py + layout.ep_offset_y), z, seq.length, true);
        return { height: z, layers: seq.length };
    }

    buildHardware(layout, values, height) {
        const r = layout.bolt_dia / 2 * 0.9;
        const nutH = Math.max(3, r * 1.6);
        const length = height + nutH * 2 + 16;
        const mat = material('hardware');
        const boltGeom = new THREE.CylinderGeometry(r, r, length, 20);
        boltGeom.rotateX(Math.PI / 2);
        boltGeom.translate(0, 0, length / 2 - nutH - 6);
        const nutGeom = new THREE.CylinderGeometry(r * 1.9, r * 1.9, nutH, 6);
        nutGeom.rotateX(Math.PI / 2);
        this.hardware = { bolts: [], bottomNuts: [], topNuts: [] };
        for (const [bx, by] of layout.bolts) {
            const x = bx - layout.plate_x / 2;
            const y = by - layout.plate_y / 2;
            const bolt = new THREE.Mesh(boltGeom, mat);
            bolt.position.set(x, y, 0);
            const nb = new THREE.Mesh(nutGeom, mat);
            nb.position.set(x, y, -nutH / 2);
            const nt = new THREE.Mesh(nutGeom, mat);
            nt.position.set(x, y, height + nutH / 2);
            nt.userData.baseZ = height + nutH / 2;
            this.hardwareRoot.add(bolt, nb, nt);
            this.hardware.bolts.push(bolt);
            this.hardware.bottomNuts.push(nb);
            this.hardware.topNuts.push(nt);
        }
    }

    setKindVisible(kind, visible) {
        if (visible) this.hiddenKinds.delete(kind);
        else this.hiddenKinds.add(kind);
        this.applyVisibility();
    }

    setBoltsVisible(visible) {
        this.showBolts = visible;
        this.hardwareRoot.visible = this.mode === 'solid' && (visible || Boolean(this.build?.bolts));
    }

    applyVisibility() {
        for (const mesh of this.meshes) {
            let visible = !this.hiddenKinds.has(mesh.userData.kind);
            if (this.build) visible = mesh.userData.index <= this.build.upTo;
            mesh.visible = visible;
            const grommetsOn = this.build
                ? (mesh.userData.index < this.build.upTo || (mesh.userData.index === this.build.upTo && this.build.grommets))
                : !this.hiddenKinds.has('grommet');
            mesh.userData.grommets.forEach((g) => { g.visible = grommetsOn; });
            const emphasise = this.build && mesh.userData.index === this.build.current;
            mesh.material.emissive?.setHex(emphasise ? 0x1d5c34 : 0x000000);
            mesh.userData.grommets.forEach((g) => g.material.emissive?.setHex(emphasise && this.build.grommets ? 0x1d5c34 : 0x000000));
        }
        if (this.hardware) {
            const on = this.build ? this.build.bolts : this.showBolts;
            this.hardwareRoot.visible = this.mode === 'solid' && Boolean(on);
            this.hardware.topNuts.forEach((n) => { n.visible = this.build ? Boolean(this.build.topNuts) : true; });
        }
    }

    /** Build guide: show layers 0..upTo, emphasise `current`. Pass null to leave build mode. */
    setBuildStep(step) {
        const previous = this.build;
        this.build = step;
        if (step) {
            // Layers that just appeared drop in from above.
            for (const mesh of this.meshes) {
                const wasVisible = previous ? mesh.userData.index <= previous.upTo : false;
                if (mesh.userData.index <= step.upTo && !wasVisible) mesh.position.z = this.targetZ(mesh) + Math.max(60, this.stackHeight * 0.6);
            }
        }
        this.applyVisibility();
        this.applyPositions(false);
    }

    targetZ(obj) {
        return obj.userData.baseZ + obj.userData.index * this.explode;
    }

    applyPositions(snap) {
        for (const layer of this.layers) layer.position.z = this.targetZ(layer);
        for (const mesh of this.meshes) {
            mesh.userData.targetZ = this.targetZ(mesh);
            if (snap) mesh.position.z = mesh.userData.targetZ;
        }
        if (this.hardware && this.meshes.length) {
            const top = this.stackHeight + (this.meshes.length - 1) * this.explode;
            const nutH = this.hardware.topNuts[0]?.geometry.parameters.height || 4;
            this.hardware.topNuts.forEach((n) => { n.position.z = top + nutH / 2; });
            const boltLen = top + nutH * 2 + 16;
            this.hardware.bolts.forEach((b) => { b.scale.z = boltLen / (this.stackHeight + nutH * 2 + 16); });
        }
    }

    tick() {
        if (!this.active) return;
        this.controls.update();
        // Ease solid meshes toward their targets (build-guide drop-in).
        for (const mesh of this.meshes) {
            const target = mesh.userData.targetZ ?? mesh.position.z;
            const d = target - mesh.position.z;
            mesh.position.z = Math.abs(d) < 0.05 ? target : mesh.position.z + d * 0.16;
        }
        // Pulse wireframe lines tied to the focused or hovered field.
        if (this.mode === 'wire') {
            const pulse = 0.55 + 0.45 * Math.sin(performance.now() / 180);
            this.wireRoot.traverse((obj) => {
                if (!obj.isLine) return;
                const on = this.highlightTags.has(obj.userData.tag);
                obj.material.color.copy(on ? HIGHLIGHT : obj.userData.color);
                obj.material.opacity = on ? pulse : (this.highlightTags.size ? 0.45 : 1);
            });
        }
        this.renderer.render(this.scene, this.camera);
        requestAnimationFrame(this.tick);
    }

    disposeGroup(group) {
        const geoms = new Set();
        group.traverse((obj) => {
            if (obj.geometry) geoms.add(obj.geometry);
            if (obj.material) obj.material.dispose();
        });
        geoms.forEach((g) => g.dispose());
        group.clear();
    }
}
