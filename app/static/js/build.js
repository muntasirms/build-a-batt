// Build stage: a step-by-step assembly guide driven by the generated parts.
// The steps come from the same assembly sequence the 3D view stacks.

import { h, render, icon, fmt } from './dom.js';
import { state } from './store.js';
import { assemblySequence } from './assembly.js';
import { staleBanner } from './results.js';

export function buildSteps() {
    const g = state.generation;
    const v = g.values;
    const layout = g.layout;
    const seq = assemblySequence(v);
    const last = seq.length - 1;
    const steps = [];
    const fcdi = v.cell_architecture !== 'battery';
    const bolts = layout?.bolts?.length || 0;
    const height = g.height || 0;
    const boltLength = Math.ceil((height + Math.max(25, v.bolt_diameter * 4)) / 5) * 5;

    steps.push({
        title: 'Before you start',
        swatch: null,
        view: { upTo: last, current: null, grommets: true, bolts: false, topNuts: false },
        body: [
            h('p', {}, 'Every part must survive your electrolyte. Check chemical compatibility before cutting anything.'),
            h('ul', {},
                h('li', {}, h('strong', {}, 'Gaskets'), ' seal the stack: flexible and compressible, around Shore 70A to 90A. EPDM, Viton, or printed TPU.'),
                h('li', {}, h('strong', {}, 'Current collectors'), ' conduct but must not corrode. Graphite plate or composite, or a copper or aluminium plate laminated with graphite foil on both sides.'),
                h('li', {}, h('strong', {}, 'Grommets'), ' keep electrolyte off the collectors\' edges. Inert and slightly thicker than the collector: EPDM, Viton, PP, PE or TPU.'),
                h('li', {}, h('strong', {}, fcdi ? 'Membranes' : 'Separators'), fcdi
                    ? ' are anion and cation exchange membranes, one of each per middle chamber.'
                    : ' depend on the chemistry: a size-exclusion separator or an ion-exchange membrane.'),
                h('li', {}, h('strong', {}, 'Electrodes'), ' sit in the flow frame windows, for example graphite felt cut to the window size.')),
            h('a', { href: '/docs/build/', target: '_blank', rel: 'noopener' }, 'Full fabrication notes in the docs'),
        ],
        facts: [`${seq.length} layers`, height ? `≈ ${fmt(height, 0)} mm stack` : null],
    });

    steps.push({
        title: 'Bolts and nuts',
        view: { upTo: -1, current: null, grommets: false, bolts: true, topNuts: false },
        body: [h('p', {}, `Thread a nut onto each bolt and stand them up, or push them up through the bottom end plate. Use washers under the nuts at both ends.`)],
        facts: [`${bolts} bolts`, `Ø${fmt(v.bolt_diameter)} mm holes`, height ? `≥ ${boltLength} mm long` : null],
    });

    for (const item of seq) {
        steps.push({
            title: item.title.charAt(0).toUpperCase() + item.title.slice(1),
            swatch: item.color,
            view: { upTo: item.index, current: item.index, grommets: false, bolts: true, topNuts: false },
            body: [h('p', {}, item.desc)],
            facts: item.kind === 'flow_frame' ? [`${fmt(v.electrode_gap)} mm thick`, `window ${fmt(v.electrode_x)} × ${fmt(v.electrode_y)} mm`]
                : item.kind === 'end_plate' ? [`${fmt(v.endplate_z)} mm thick`]
                : (item.kind === 'flow_frame_middle' || item.kind === 'flow_frame_diluate') ? [`${fmt(v.middle_gap)} mm thick`]
                : [],
        });
        if (item.grommets) {
            steps.push({
                title: 'Grommets',
                swatch: '#9b8fb0',
                view: { upTo: item.index, current: item.index, grommets: true, bolts: true, topNuts: false },
                body: [h('p', {}, item.grommetText)],
                facts: [`${layout?.ports?.length || 4} grommets`, `Ø${fmt(v.grommet_outer_diameter - v.grommet_fit_tolerance)} mm`],
            });
        }
    }

    steps.push({
        title: 'Clamp the stack',
        view: { upTo: last, current: null, grommets: true, bolts: true, topNuts: true },
        body: [
            h('p', {}, 'Add washers and the top nuts. Tighten a little at a time in a criss-cross (star) pattern so every gasket compresses evenly.'),
            h('p', {}, 'Stop once the gaskets are evenly compressed. Overtightening can crack plates or squeeze gaskets into the channels.'),
        ],
        facts: [],
    });

    steps.push({
        title: 'Plumbing and leak test',
        view: { upTo: last, current: null, grommets: true, bolts: true, topNuts: true },
        body: [
            h('p', {}, fcdi
                ? 'Connect the corner ports to the flow-electrode loops and the side ports to the middle stream loops. Each stream enters and leaves on opposite corners or sides.'
                : 'Connect the anolyte to one diagonal pair of ports and the catholyte to the other. Each electrolyte enters and leaves on opposite corners.'),
            h('p', {}, v.use_hose_barbs
                ? 'Push the tubing onto the hose barbs.'
                : 'Tap the ports for your fittings. Each stream has two ports at each end of the stack, so either feed both or plug the ones you do not use.'),
            h('p', {}, 'Before using real electrolyte, run water through every stream and check for leaks, both out of the stack and between streams.'),
        ],
        facts: [],
    });
    return steps;
}

export function renderBuildPanel(panel, { stack, onGenerate, onBack }) {
    const g = state.generation;
    if (g.status !== 'done') {
        render(panel, h('div', { class: 'panel-scroll' },
            h('div', { class: 'stage-title' },
                h('span', { class: 'eyebrow accent' }, 'Build guide'),
                h('h2', {}, 'Generate your design first'),
                h('p', {}, 'The guide steps through the parts generated from your design, so it needs them first. Generating takes a few seconds to a minute.')),
            h('button', { type: 'button', class: 'btn btn-primary btn-lg btn-block', onClick: onGenerate, disabled: g.status === 'running' },
                g.status === 'running' ? 'Generating…' : 'Generate assembly'),
            h('button', { type: 'button', class: 'btn', onClick: onBack }, icon('arrowLeft'), 'Back to the design')));
        stack?.setBuildStep(null);
        return;
    }

    const steps = buildSteps();
    const i = Math.min(Math.max(0, state.ui.buildStep), steps.length - 1);
    state.ui.buildStep = i;
    const step = steps[i];
    stack?.setBuildStep(step.view);

    const go = (n) => {
        state.ui.buildStep = Math.min(Math.max(0, n), steps.length - 1);
        renderBuildPanel(panel, { stack, onGenerate, onBack });
        panel.querySelector('.build-current h3')?.focus({ preventScroll: true });
    };
    panel._buildGo = go;
    panel._buildIndex = i;

    render(panel,
        h('div', { class: 'panel-scroll' },
            staleBanner(onGenerate),
            h('div', { class: 'stage-title' },
                h('span', { class: 'eyebrow accent' }, 'Build guide'),
                h('div', { class: 'build-progress' },
                    h('span', {}, `Step ${i + 1} of ${steps.length}`),
                    h('div', { class: 'track', 'aria-hidden': 'true' }, h('div', { class: 'fill', style: { width: `${((i + 1) / steps.length) * 100}%` } })))),
            h('article', { class: 'build-current', 'aria-live': 'polite' },
                h('h3', { tabindex: '-1' }, step.title),
                step.body,
                step.facts?.filter(Boolean).length ? h('div', { class: 'facts' }, step.facts.filter(Boolean).map((f) => h('span', { class: 'fact' }, f))) : null),
            h('div', { class: 'row' },
                h('button', { type: 'button', class: 'btn', disabled: i === 0, onClick: () => go(i - 1) }, icon('arrowLeft'), 'Back'),
                h('button', { type: 'button', class: 'btn btn-primary', disabled: i === steps.length - 1, onClick: () => go(i + 1) }, 'Next', icon('arrowRight'))),
            h('p', { class: 'subtle', style: { margin: 0, fontSize: '12px' } }, 'Tip: the arrow keys step through the guide.'),
            h('section', { 'aria-labelledby': 'all-steps-h', class: 'fields' },
                h('h2', { id: 'all-steps-h' }, 'All steps'),
                h('ol', { class: 'step-list' }, steps.map((s, n) => h('li', {},
                    h('button', {
                        type: 'button', class: n < i ? 'done' : '', 'aria-current': n === i ? 'step' : null,
                        onClick: () => go(n),
                    },
                    h('span', { class: 'n' }, String(n + 1)),
                    s.swatch ? h('span', { class: 'sw', style: { background: s.swatch }, 'aria-hidden': 'true' }) : h('span', { class: 'sw', 'aria-hidden': 'true' }),
                    s.title)))))));
}
