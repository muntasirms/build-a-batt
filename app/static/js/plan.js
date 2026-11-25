// Plan view: an SVG top view of one layer, drawn from the /wireframe layout.
// Layout coordinates are millimetres with the origin at the plate's lower-left
// corner and y pointing up; SVG y points down, so every y goes through Y().

import { h } from './dom.js';
import { fmt } from './dom.js';

export const LAYERS = [
    { id: 'frame', label: 'Electrode frame' },
    { id: 'middle', label: 'Middle frame', archs: ['fcdi_3', 'fcdi_4'] },
    { id: 'diluate', label: 'Diluate frame', archs: ['fcdi_4'] },
    { id: 'gasket', label: 'Gasket' },
    { id: 'collector', label: 'Current collector' },
    { id: 'endplate', label: 'End plate' },
];

export function layersFor(arch) {
    return LAYERS.filter((l) => !l.archs || l.archs.includes(arch))
        .map((l) => (l.id === 'middle' && arch === 'fcdi_4' ? { ...l, label: 'Concentrate frame' } : l));
}

/** Which stream each frame layer carries, for colour. */
export function streamFor(layer, arch) {
    if (layer === 'frame') return arch === 'battery' ? 'anolyte' : 'electrode';
    if (layer === 'middle') return arch === 'fcdi_4' ? 'concentrate' : 'diluate';
    if (layer === 'diluate') return 'diluate';
    return null;
}

const STREAM_LABEL = {
    anolyte: 'Anolyte path',
    electrode: 'Flow electrode path',
    concentrate: 'Concentrate path',
    diluate: 'Diluate path',
};
export const streamLabel = (s) => STREAM_LABEL[s];

function near(points, [px, py], radius) {
    return points.some(([x, y]) => Math.hypot(x - px, y - py) <= radius);
}

export function renderPlan(layout, values, layer) {
    const px = layout.plate_x;
    const py = layout.plate_y;
    const Y = (y) => py - y;
    const arch = layout.cell_architecture || values.cell_architecture;
    const radius = Math.min(px, py) * (values.fillet_ratio ?? 0.04);

    // Outline of this layer, relative to the flow frame.
    let ox = 0;
    let oy = 0;
    let outlineClass = 'frame';
    if (layer === 'gasket') { ox = layout.g_offset_x; oy = layout.g_offset_y; outlineClass = 'gasket'; }
    if (layer === 'collector') { ox = layout.cc_offset_x; oy = layout.cc_offset_y; outlineClass = 'collector'; }
    if (layer === 'endplate') { ox = layout.ep_offset_x; oy = layout.ep_offset_y; outlineClass = 'endplate'; }

    const tab = layer === 'collector' && layout.cc_tab_length > 0 ? {
        x0: px + ox / 2,
        x1: px + ox / 2 + layout.cc_tab_length,
        cy: py / 2 + layout.cc_tab_offset_y,
        w: layout.cc_tab_width,
    } : null;

    // View box: the outline plus room for dimension lines on every side.
    const span = Math.max(px + ox, py + oy);
    const gap = span * 0.07;
    const minX = -ox / 2 - gap * 1.8;
    const maxX = Math.max(px + ox / 2, tab ? tab.x1 : 0) + gap * 1.8;
    const minY = -oy / 2 - gap * 1.8;
    const maxY = py + oy / 2 + gap * 1.8;
    const fontSize = span * 0.03;

    const svg = h('svg', {
        class: 'plan-svg',
        viewBox: `${minX} ${py - maxY} ${maxX - minX} ${maxY - minY}`,
        preserveAspectRatio: 'xMidYMid meet',
        role: 'img',
        'aria-label': `Plan view of the ${layer} layer, ${fmt(px)} by ${fmt(py)} mm`,
    });

    const tagged = (el, tags) => { el.dataset.tags = tags; return el; };

    // Outline
    svg.append(tagged(h('rect', {
        class: `outline ${outlineClass}`,
        x: -ox / 2, y: Y(py + oy / 2), width: px + ox, height: py + oy, rx: radius,
    }, h('title', {}, `${fmt(px + ox)} × ${fmt(py + oy)} mm outline`)), 'plate'));

    if (tab) {
        svg.append(tagged(h('rect', {
            class: 'tab', x: tab.x0 - radius, y: Y(tab.cy + tab.w / 2), width: tab.x1 - tab.x0 + radius, height: tab.w, rx: Math.min(radius, tab.w / 4),
        }, h('title', {}, `Terminal tab ${fmt(layout.cc_tab_length)} × ${fmt(tab.w)} mm`)), 'tab'));
        if (values.current_collector_tab_hole_radius > 0) {
            svg.append(tagged(h('circle', {
                class: 'hole', cx: tab.x1 - Math.min(tab.w / 2, layout.cc_tab_length / 2), cy: Y(tab.cy), r: values.current_collector_tab_hole_radius,
            }), 'tab'));
        }
    }

    // Electrode window (cut through gaskets and frames)
    const e = layout.electrode;
    const isFrame = layer === 'frame' || layer === 'middle' || layer === 'diluate';
    if (isFrame || layer === 'gasket') {
        svg.append(tagged(h('rect', {
            class: isFrame ? 'window' : 'window cut',
            x: e.cx - e.w / 2, y: Y(e.cy + e.h / 2), width: e.w, height: e.h,
        }, h('title', {}, `Electrode window ${fmt(e.w)} × ${fmt(e.h)} mm`)), 'electrode'));
    }

    // Channels and manifolds
    const stream = streamFor(layer, arch);
    let fingers = [];
    let trunks = [];
    if (layer === 'frame') { fingers = layout.fingers; trunks = layout.trunks; }
    if (layer === 'middle') { fingers = layout.fingers_middle; trunks = layout.trunks_middle; }
    if (layer === 'diluate') { fingers = layout.fingers_diluate || layout.fingers_middle; trunks = layout.trunks_diluate || layout.trunks_middle; }

    const g = h('g', {});
    const drawShape = (f) => {
        if (f.type === 'rectangle') {
            g.append(tagged(h('rect', { class: `channel s-${stream}`, x: f.cx - f.w / 2, y: Y(f.cy + f.h / 2), width: f.w, height: f.h }), 'fingers'));
        } else if (f.type === 'polygon') {
            g.append(tagged(h('polygon', { class: `channel s-${stream}`, points: f.points.map(([x, y]) => `${x},${Y(y)}`).join(' ') }), 'fingers'));
        } else if (f.type === 'circle') {
            g.append(tagged(h('circle', { class: `channel s-${stream}`, cx: f.cx, cy: Y(f.cy), r: f.r }), 'fingers'));
        } else if (f.type === 'clip_rect' && f.shapes) {
            f.shapes.forEach(drawShape);
        }
    };
    (fingers || []).forEach(drawShape);
    (trunks || []).forEach((t) => {
        g.append(tagged(h('polygon', { class: `trunk s-${stream}`, points: t.points.map(([x, y]) => `${x},${Y(y)}`).join(' ') }), 'trunks'));
    });
    if (layer === 'diluate') g.setAttribute('transform', `translate(${px} 0) scale(-1 1)`);
    svg.append(g);

    // Bolt holes
    for (const [bx, by] of layout.bolts) {
        svg.append(tagged(h('circle', { class: 'hole', cx: bx, cy: Y(by), r: layout.bolt_dia / 2 },
            h('title', {}, `Bolt hole Ø${fmt(layout.bolt_dia)} mm`)), 'bolts'));
    }

    // Ports, coloured by the stream this layer connects to them. Each manifold
    // ends in a short connector with a vertex inside the port it feeds.
    const mirror = ([x, y]) => (layer === 'diluate' ? [px - x, y] : [x, y]);
    const trunkPts = (trunks || []).flatMap((t) => (t.points || []).map(mirror));
    const portDia = layer === 'collector' ? layout.cc_port_dia : layout.port_dia;
    for (const port of layout.ports) {
        const connected = stream && near(trunkPts, port, layout.port_dia / 2 + 0.5);
        let cls = 'port';
        if (connected) cls += ` s-${stream}`;
        else if (layer === 'frame' && arch === 'battery' && (layout.primary_ports || []).some((p) => near([p], port, 0.1))) cls += ' s-catholyte';
        svg.append(tagged(h('circle', { class: cls, cx: port[0], cy: Y(port[1]), r: portDia / 2 },
            h('title', {}, layer === 'collector' ? `Grommet bore Ø${fmt(portDia)} mm` : `Port Ø${fmt(portDia)} mm`)), 'ports'));
    }

    // Dimensions
    const dim = (x1, y1, x2, y2, label, tags, vertical = false) => {
        const tick = span * 0.012;
        const lines = vertical
            ? [h('line', { x1, y1: Y(y1), x2, y2: Y(y2) }),
               h('line', { x1: x1 - tick, y1: Y(y1), x2: x1 + tick, y2: Y(y1) }),
               h('line', { x1: x1 - tick, y1: Y(y2), x2: x1 + tick, y2: Y(y2) })]
            : [h('line', { x1, y1: Y(y1), x2, y2: Y(y2) }),
               h('line', { x1, y1: Y(y1) - tick, x2: x1, y2: Y(y1) + tick }),
               h('line', { x1: x2, y1: Y(y1) - tick, x2, y2: Y(y1) + tick })];
        const tx = vertical ? x1 : (x1 + x2) / 2;
        const ty = vertical ? (Y(y1) + Y(y2)) / 2 : Y(y1);
        const text = vertical
            ? h('text', { x: tx, y: ty, 'font-size': fontSize, 'text-anchor': 'middle', transform: `rotate(-90 ${tx} ${ty}) translate(0 ${-fontSize * 0.45})` }, label)
            : h('text', { x: tx, y: ty - fontSize * 0.45, 'font-size': fontSize, 'text-anchor': 'middle' }, label);
        const group = h('g', { class: 'dim' }, lines, text);
        group.dataset.tags = tags;
        svg.append(group);
    };
    const outerTop = py + oy / 2;
    const outerLeft = -ox / 2;
    dim(outerLeft, outerTop + gap, outerLeft + px + ox, outerTop + gap, `${fmt(px + ox)} mm`, 'plate');
    dim(outerLeft - gap, -oy / 2, outerLeft - gap, outerTop, `${fmt(py + oy)} mm`, 'plate', true);
    if (isFrame || layer === 'gasket') {
        const below = -oy / 2 - gap;
        dim(e.cx - e.w / 2, below, e.cx + e.w / 2, below, `window ${fmt(e.w)}`, 'electrode');
        const right = Math.max(px + ox / 2, tab ? tab.x1 : 0) + gap;
        dim(right, e.cy - e.h / 2, right, e.cy + e.h / 2, `window ${fmt(e.h)}`, 'electrode', true);
    }

    return svg;
}

export function highlightPlan(svg, tags) {
    if (!svg) return;
    const active = new Set(tags || []);
    svg.querySelectorAll('[data-tags]').forEach((el) => {
        el.classList.toggle('hl', active.has(el.dataset.tags));
    });
}
