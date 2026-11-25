// First-run page: what the tool makes, how it works, and where to start.

import { h, render, fmt } from './dom.js';
import { state, savedDesign } from './store.js';

const ARCHS = [
    {
        value: 'battery', streams: ['var(--anolyte)', 'var(--catholyte)'], count: 2,
        title: 'Redox flow battery', img: 'arch_rfb.jpg',
        text: 'Anolyte and catholyte on either side of one separator. Add cells with bipolar plates to build a stack.',
        cta: 'Start a battery', preset: null,
    },
    {
        value: 'fcdi_3', streams: ['var(--flow-electrode)', 'var(--diluate)'], count: 3,
        title: 'Flow capacitive deionization', img: 'arch_fcdi3.jpg',
        text: 'Flow electrodes around a middle desalination chamber fed from side ports. Also fits electrodialysis.',
        cta: 'Start a 3-stream cell', preset: 'fcdi-3-stream',
    },
    {
        value: 'fcdi_4', streams: ['var(--flow-electrode)', 'var(--concentrate)', 'var(--diluate)'], count: 4,
        title: 'FCDI with paired chambers', img: 'arch_fcdi4.jpg',
        text: 'Repeating concentrate and diluate chambers between ion-exchange membranes, each with its own manifold.',
        cta: 'Start a 4-stream cell', preset: 'fcdi-4-stream',
    },
];

const STREAMS = { battery: 2, fcdi_3: 3, fcdi_4: 4 };

function streamsChip(colors, count) {
    return h('div', { class: 'streams' },
        colors.map((c) => h('span', { class: 'sw', style: { background: c }, 'aria-hidden': 'true' })),
        h('span', { class: 'mono' }, `${count} streams`));
}

function presetSpec(p) {
    const v = p.parameters;
    const area = (v.electrode_x * v.electrode_y) / 100;
    return `${fmt(v.plate_x, 0)} mm · ${fmt(area, 0)} cm² · ${STREAMS[v.cell_architecture] || 2} streams`;
}

export function renderWelcome(root, { onStartArchitecture, onStartPreset, onResume, onImport }) {
    const saved = savedDesign();
    render(root, h('div', { class: 'welcome-inner' },
        saved ? h('div', { class: 'resume' },
            h('p', {}, 'Pick up where you left off: ', h('strong', {}, saved.baseline?.name || 'your last design'), '.'),
            h('button', { type: 'button', class: 'btn btn-primary', onClick: onResume }, 'Continue your design')) : null,

        h('section', { class: 'hero' },
            h('div', { class: 'hero-text' },
                h('div', { class: 'eyebrow accent' }, 'Open-source parametric CAD for flow electrochemical cells'),
                h('h1', {}, 'Design a flow cell stack. Download every part, ready to cut.'),
                h('p', { class: 'lede' },
                    'Build a Batt turns one set of dimensions into a complete stack of end plates, current collectors, gaskets, flow frames and membranes. ',
                    'Check the geometry live as you edit, then download DXF for laser, waterjet or die cutting, STEP and STL for printing and CFD, and a bill of materials.'),
                h('ol', { class: 'how' },
                    h('li', {}, h('span', { class: 'num' }, '1'), h('strong', {}, 'Pick a start'), h('span', {}, 'A reactor type or a proven cell')),
                    h('li', {}, h('span', { class: 'num' }, '2'), h('strong', {}, 'Fit your hardware'), h('span', {}, 'Sizes, bolts, tubing, cell count')),
                    h('li', {}, h('span', { class: 'num' }, '3'), h('strong', {}, 'Generate'), h('span', {}, '3D stack, DXF, STEP, bill of materials')),
                    h('li', {}, h('span', { class: 'num' }, '4'), h('strong', {}, 'Build it'), h('span', {}, 'A step-by-step assembly guide')))),
            h('figure', {},
                h('div', { class: 'well' },
                    h('img', { src: '/static/img/stack.jpg', width: 360, height: 393, alt: 'Exploded 200 mm flow cell: end plates, copper current collectors, gaskets, anode and cathode flow frames and a separator, with the anolyte and catholyte streams' })),
                h('figcaption', {}, 'One generated stack, exploded. Every layer is a part you can download.'))),

        h('section', { class: 'w-section', 'aria-labelledby': 'arch-h' },
            h('div', { class: 'w-section-head' },
                h('h2', { id: 'arch-h' }, 'Start from a reactor type'),
                h('span', { class: 'subtle' }, 'Sensible 200 mm defaults you can resize')),
            h('div', { class: 'cards' }, ARCHS.map((a) => h('button', {
                type: 'button', class: 'card', onClick: () => onStartArchitecture(a),
            },
            h('div', { class: 'img' }, h('img', { src: `/static/img/${a.img}`, alt: '' })),
            h('div', { class: 'body' },
                streamsChip(a.streams, a.count),
                h('h3', {}, a.title),
                h('p', {}, a.text),
                h('span', { class: 'cta' }, a.cta)))))),

        h('section', { class: 'w-section', 'aria-labelledby': 'preset-h' },
            h('div', { class: 'w-section-head' },
                h('h2', { id: 'preset-h' }, 'Or start from a proven cell'),
                h('span', { class: 'subtle' }, 'Exact parameters, editable after loading')),
            h('div', { class: 'cards small' }, state.presets.map((p) => h('button', {
                type: 'button', class: p.featured ? 'card featured' : 'card', onClick: () => onStartPreset(p.slug),
            },
            h('div', { class: 'img' },
                h('img', { src: `/static/img/${p.image}`, alt: '' }),
                p.featured ? h('span', { class: 'tagline' }, 'Good first build') : null),
            h('div', { class: 'body' },
                h('h3', {}, p.name),
                h('div', { class: 'spec' }, presetSpec(p)),
                h('p', {}, p.summary)))))),

        h('section', { class: 'w-foot' },
            h('p', {}, 'Already have a ', h('span', { class: 'code-inline' }, 'build_parameters.json'), '? Every download includes one.'),
            h('div', { class: 'row' },
                h('button', { type: 'button', class: 'btn', onClick: onImport }, 'Import JSON'),
                h('a', { class: 'btn btn-quiet', href: '/docs/', target: '_blank', rel: 'noopener' }, 'Read the docs'),
                h('a', { class: 'btn btn-quiet', href: '/docs/scripting/', target: '_blank', rel: 'noopener' }, 'Use it from Python')))));
}
