// Generate stage panel: progress, downloads, part toggles and the hand-off to the build guide.

import { h, render, icon, fmt } from './dom.js';
import { state, designHash } from './store.js';
import { assemblySequence, partCounts, PARTS } from './assembly.js';
import { zipURL } from './api.js';

const FILES = [
    ['DXF', 'Every flat part, for laser, waterjet or die cutting'],
    ['STEP · STL', '3D parts for printing, CNC and your own CAD'],
    ['Fluid', 'The wetted domain of each stream, ready to mesh for CFD'],
    ['BOM', 'Bill of materials for this cell count'],
    ['JSON', 'build_parameters.json regenerates this exact cell'],
];

export function staleBanner(onRegenerate) {
    const g = state.generation;
    if (g.status !== 'done' || g.hash === designHash()) return null;
    return h('div', { class: 'callout warn' },
        h('span', { class: 'eyebrow' }, 'Out of date'),
        h('p', {}, 'You have changed the design since these parts were generated. Downloads and the build guide still show the earlier version.'),
        h('button', { type: 'button', class: 'btn', onClick: onRegenerate }, icon('refresh'), 'Regenerate'));
}

export function renderResultsPanel(panel, { onGenerate, onBuild, onBack, onCopyLink, stack }) {
    const g = state.generation;
    let body;

    if (g.status === 'running') {
        body = [
            h('div', { class: 'stage-title' },
                h('span', { class: 'eyebrow accent' }, 'Generating'),
                h('h2', {}, 'Building every part'),
                h('p', {}, 'The CAD kernel is cutting the frames, gaskets, collectors, membranes and end plates, then exporting DXF, STEP and STL. Large stacks can take a minute.')),
            h('div', { class: 'bar', role: 'progressbar', 'aria-label': 'Generating' }),
            h('button', { type: 'button', class: 'btn', onClick: onBack }, icon('arrowLeft'), 'Back to the design'),
        ];
    } else if (g.status === 'error') {
        body = [
            h('div', { class: 'callout error' },
                h('span', { class: 'eyebrow' }, 'Generation failed'),
                h('p', {}, g.error?.kind === 'geometry'
                    ? 'One of the parts could not be built with these dimensions. Diagnostics, under the viewer, names the step and the values involved.'
                    : (g.error?.message || 'The server could not finish the generation.'))),
            h('div', { class: 'row' },
                h('button', { type: 'button', class: 'btn btn-primary', onClick: onBack }, icon('arrowLeft'), 'Back to the design'),
                h('button', { type: 'button', class: 'btn', onClick: onGenerate }, icon('refresh'), 'Try again')),
        ];
    } else if (g.status === 'done') {
        const v = g.values;
        const seq = assemblySequence(v);
        const counts = partCounts(seq);
        const collectors = (counts.endplate_cc || 0) + (counts.bipolar_cc || 0);
        const grommets = collectors * (g.layout?.ports?.length || 4);
        const area = (v.electrode_x * v.electrode_y) / 100;
        const rows = Object.entries(counts).map(([kind, n]) => partRow(kind, n === 1 ? PARTS[kind].label : PARTS[kind].plural, n, stack));
        rows.push(partRow('grommet', 'Grommets', grommets, stack));
        rows.push(boltRow(g.layout?.bolts?.length || 0, stack));

        body = [
            staleBanner(onGenerate),
            h('div', { class: 'stage-title' },
                h('span', { class: 'eyebrow accent' }, 'Generated'),
                h('h2', {}, 'Your stack is ready to make'),
                h('p', {},
                    `${fmt(area * v.num_cells, 0)} cm² of active area across ${v.num_cells} cell${v.num_cells === 1 ? '' : 's'}`,
                    g.height ? `, about ${fmt(g.height, 0)} mm tall before clamping` : '',
                    '. Download the files, then follow the build guide for these exact parts.')),
            h('a', { class: 'btn btn-primary btn-lg btn-block', href: zipURL(g.sessionId), download: '' }, icon('download'), 'Download all files (.zip)'),
            h('ul', { class: 'files' }, FILES.map(([k, t]) => h('li', {}, h('span', { class: 'kind' }, k), h('span', {}, t)))),
            h('section', { class: 'fields', 'aria-labelledby': 'parts-h' },
                h('div', { class: 'section-head' }, h('h2', { id: 'parts-h' }, 'Parts in the stack'), h('span', { class: 'subtle' }, 'Toggle to look inside')),
                h('div', { class: 'parts' }, rows)),
            h('div', { class: 'callout' },
                h('span', { class: 'eyebrow' }, 'Next: assemble it'),
                h('p', {}, 'A step-by-step guide for your parts: materials, stacking order, grommets, clamping and a leak test.'),
                h('button', { type: 'button', class: 'btn btn-primary', onClick: onBuild }, 'Open the build guide', icon('arrowRight'))),
            h('div', { class: 'row' },
                h('button', { type: 'button', class: 'btn', onClick: onCopyLink }, icon('link'), 'Copy share link'),
                h('button', { type: 'button', class: 'btn', onClick: onBack }, icon('arrowLeft'), 'Back to editing')),
            g.warnings?.length ? h('p', { class: 'subtle', style: { margin: 0, fontSize: '12.5px' } },
                `${g.warnings.length} note${g.warnings.length === 1 ? '' : 's'} from the generator are listed under the viewer. They are also saved in generation_report.json.`) : null,
        ];
    } else {
        body = [
            h('div', { class: 'stage-title' },
                h('h2', {}, 'Nothing generated yet'),
                h('p', {}, 'Generate the assembly to get the 3D parts, the download and the build guide.')),
            h('button', { type: 'button', class: 'btn btn-primary btn-lg btn-block', onClick: onGenerate }, 'Generate assembly'),
            h('button', { type: 'button', class: 'btn', onClick: onBack }, icon('arrowLeft'), 'Back to the design'),
        ];
    }
    render(panel, h('div', { class: 'panel-scroll' }, body));
}

function partRow(kind, label, n, stack) {
    const id = `part-${kind}`;
    return h('label', { class: 'part-row', for: id },
        h('input', {
            type: 'checkbox', id, checked: !stack?.hiddenKinds.has(kind),
            onChange: (e) => stack?.setKindVisible(kind, e.target.checked),
        }),
        h('span', { class: 'sw', style: { background: PARTS[kind].color }, 'aria-hidden': 'true' }),
        h('span', { class: 'name' }, label),
        h('span', { class: 'n' }, String(n)));
}

function boltRow(n, stack) {
    return h('label', { class: 'part-row', for: 'part-bolts' },
        h('input', {
            type: 'checkbox', id: 'part-bolts', checked: Boolean(stack?.showBolts),
            onChange: (e) => stack?.setBoltsVisible(e.target.checked),
        }),
        h('span', { class: 'sw', style: { background: '#b8bcc2' }, 'aria-hidden': 'true' }),
        h('span', { class: 'name' }, 'Bolts and nuts'),
        h('span', { class: 'n' }, String(n)));
}
