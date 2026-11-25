// Boot, routing between stages, the live geometry check, generation and the viewer.

import { h, render, $, toast, debounce, icon } from './dom.js';
import * as store from './store.js';
import { getJSON, checkDesign, generateDesign } from './api.js';
import { initForm, renderDesignPanel, focusField } from './form.js';
import { renderPlan, highlightPlan, layersFor, streamFor, streamLabel } from './plan.js';
import { initDiagnostics } from './diagnostics.js';
import { renderWelcome } from './welcome.js';
import { initRecipes, openRecipes } from './recipes.js';
import { initJSONDialog, openJSON } from './json-dialog.js';
import { renderResultsPanel } from './results.js';
import { renderBuildPanel } from './build.js';

const { state, on, emit } = store;

const els = {
    welcome: $('#welcome'),
    workspace: $('#workspace'),
    panel: $('#panel'),
    plan: $('#plan'),
    stack3d: $('#stack3d'),
    status: $('#viewport-status'),
    legend: $('#viewport-legend'),
    overlay: $('#viewport-overlay'),
    chips: $('#layer-chips'),
    explode: $('#explode'),
    explodeRange: $('#explode-range'),
    explodeOut: $('#explode-out'),
    designName: $('#design-name'),
    stepper: $('#stepper'),
    toolRecipes: $('#tool-recipes'),
    toolJSON: $('#tool-json'),
    toolLink: $('#tool-link'),
};

// ── 3D view, loaded on first use so the plan view paints immediately ────────

let stack = null;
let stackPromise = null;
function getStack() {
    if (stack) return Promise.resolve(stack);
    if (!stackPromise) {
        stackPromise = import('./stack.js').then((mod) => {
            stack = new mod.StackView(els.stack3d);
            stack.setExplode(state.ui.explode);
            return stack;
        });
    }
    return stackPromise;
}

// ── Live geometry check ─────────────────────────────────────────────────────

let checkAbort = null;

async function runCheck() {
    if (state.stage === 'welcome') return;
    if (store.hasInvalidFields()) return;
    const hash = store.designHash();
    if (hash === state.check.hash && (state.check.status === 'ok' || state.check.status === 'error')) return;
    checkAbort?.abort();
    checkAbort = new AbortController();
    state.check.status = 'checking';
    emit('check');
    const r = await checkDesign(store.payload(), checkAbort.signal);
    if (r.kind === 'aborted') return;
    state.check.hash = hash;
    if (r.ok) {
        Object.assign(state.check, { status: 'ok', layout: r.layout, warnings: r.warnings, error: null, suspect: null, lastValid: { ...state.values } });
    } else {
        Object.assign(state.check, { status: 'error', error: r, warnings: r.warnings || [], suspect: state.ui.lastEdited });
    }
    emit('check');
}
const scheduleCheck = debounce(runCheck, 250);

on('values', (d) => {
    if (!d.invalid) scheduleCheck();
    updateHeader();
});
on('design', () => {
    state.check = { status: 'idle', layout: state.check.layout, warnings: [], error: null, suspect: null, hash: null };
    runCheck();
});

// ── Generation ──────────────────────────────────────────────────────────────

/** Generate the parts. `stage` is where to show progress and results: the
 *  Generate stage by default, or the build guide when started from there. */
async function startGeneration({ stage = 'generate' } = {}) {
    if (store.hasInvalidFields() || state.check.status === 'error') {
        setStage('design');
        toast('Fix the errors in the design before generating.');
        return;
    }
    if (state.generation.status === 'running') return;
    const hash = store.designHash();
    const values = { ...state.values };
    const payload = store.payload();
    state.generation = { status: 'running', sessionId: null, files: [], warnings: [], error: null, hash, values };
    setStage(stage);
    emit('generation');

    let layout = state.check.hash === hash ? state.check.layout : null;
    const [result, check] = await Promise.all([generateDesign(payload), layout ? null : checkDesign(payload)]);
    if (!layout && check?.ok) layout = check.layout;

    if (!result.ok) {
        state.generation = { status: 'error', error: result, warnings: result.warnings || [], hash, values };
        emit('generation');
        return;
    }
    state.generation = { status: 'done', sessionId: result.sessionId, files: result.files, warnings: result.warnings, error: null, hash, values, layout };
    emit('generation');
    try {
        const s = await getStack();
        const info = await s.loadSolids(result.sessionId, values, layout);
        state.generation.height = info.height;
        state.generation.solidsLoaded = true;
    } catch (err) {
        console.error(err);
        toast('The parts were generated, but the 3D preview could not load them. The download still works.');
    }
    emit('generation');
}

on('generation', () => {
    updateHeader();
    if (state.stage === 'generate') renderResults();
    if (state.stage === 'build') renderBuild();
    updateViewer();
});

// ── Stages ──────────────────────────────────────────────────────────────────

function setStage(stage) {
    store.setStage(stage);
}

function renderResults() {
    renderResultsPanel(els.panel, {
        stack,
        onGenerate: () => startGeneration(),
        onBuild: () => { state.ui.buildStep = 0; setStage('build'); },
        onBack: () => setStage('design'),
        onCopyLink: copyLink,
    });
}

function renderBuild() {
    renderBuildPanel(els.panel, {
        stack,
        onGenerate: () => startGeneration({ stage: 'build' }),
        onBack: () => setStage('design'),
    });
}

on('stage', () => {
    const s = state.stage;
    els.welcome.hidden = s !== 'welcome';
    els.workspace.hidden = s === 'welcome';
    if (s === 'welcome') {
        renderWelcome(els.welcome, welcomeHandlers);
        els.welcome.scrollTop = 0;
    }
    if (s === 'design') {
        stack?.setBuildStep(null);
        renderDesignPanel();
    }
    if (s === 'generate') {
        stack?.setBuildStep(null);
        state.ui.view = 'stack';
        renderResults();
    }
    if (s === 'build') {
        state.ui.view = 'stack';
        renderBuild();
    }
    if (s !== 'welcome') runCheck();
    updateHeader();
    updateViewer();
});

// ── Header ──────────────────────────────────────────────────────────────────

function updateHeader() {
    const s = state.stage;
    const inApp = s !== 'welcome';
    els.designName.hidden = !inApp;
    els.stepper.hidden = !inApp;
    els.toolRecipes.hidden = !inApp;
    els.toolLink.hidden = !inApp;
    els.toolRecipes.classList.toggle('emph', s === 'design');
    if (!inApp) return;

    const n = store.changedKeys().length;
    render(els.designName, state.baseline.name, n ? h('span', { class: 'subtle' }, `· ${n} change${n === 1 ? '' : 's'}`) : null);

    const c = state.check;
    const g = state.generation;
    const checkDot = store.hasInvalidFields() || c.status === 'error' ? 'error'
        : c.status === 'checking' ? 'busy'
        : (c.warnings || []).some((w) => w.severity === 'warning') ? 'warn' : 'ok';
    const genDot = g.status === 'running' ? 'busy' : g.status === 'error' ? 'error'
        : g.status === 'done' ? (g.hash === store.designHash() ? 'ok' : 'warn') : null;

    const step = (id, num, label, dot, title) => h('button', {
        type: 'button', class: 'step-btn', title,
        'aria-current': s === id ? 'step' : null,
        onClick: () => setStage(id),
    }, h('span', { class: 'num' }, num), label, dot ? h('span', { class: `dot ${dot}`, 'aria-hidden': 'true' }) : null);

    render(els.stepper,
        step('design', '1', 'Design', checkDot, { ok: 'Geometry checks out', warn: 'Geometry has warnings', error: 'Design has errors', busy: 'Checking geometry' }[checkDot]),
        h('span', { class: 'sep', 'aria-hidden': 'true' }),
        step('generate', '2', 'Generate', genDot, genDot === 'warn' ? 'Generated parts are out of date' : null),
        h('span', { class: 'sep', 'aria-hidden': 'true' }),
        step('build', '3', 'Build', null));
}

// ── Viewer ──────────────────────────────────────────────────────────────────

let planSvg = null;
let lastPlanKey = '';
let lastWireLayout = null;

function activeTags() {
    const key = state.ui.focusKey || state.ui.hoverKey;
    return key ? state.byKey[key]?.tags || [] : [];
}

function updateViewer() {
    if (state.stage === 'welcome') { stack?.setActive(false); return; }
    const view = state.ui.view;
    const layout = state.check.layout;
    const arch = state.values.cell_architecture;
    const solid = (state.stage === 'generate' || state.stage === 'build') && state.generation.status === 'done' && state.generation.solidsLoaded;

    document.querySelectorAll('[data-view]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === view)));
    els.plan.hidden = view !== 'plan';
    els.stack3d.hidden = view !== 'stack';
    els.explode.hidden = view !== 'stack';
    els.chips.hidden = view !== 'plan';

    // Layer chips
    const layers = layersFor(arch);
    if (!layers.some((l) => l.id === state.ui.planLayer)) state.ui.planLayer = 'frame';
    render(els.chips, layers.map((l) => h('button', {
        type: 'button', class: 'chip', 'aria-pressed': String(state.ui.planLayer === l.id),
        onClick: () => { state.ui.planLayer = l.id; updateViewer(); },
    }, l.label)));

    // Plan
    if (view === 'plan') {
        stack?.setActive(false);
        const key = `${state.check.hash}|${state.ui.planLayer}|${layout ? 1 : 0}`;
        if (layout && key !== lastPlanKey) {
            try {
                planSvg = renderPlan(layout, state.check.lastValid || state.values, state.ui.planLayer);
                render(els.plan, planSvg);
            } catch (err) {
                console.error(err);
                render(els.plan, h('p', { class: 'empty' }, 'This layer could not be drawn.'));
                planSvg = null;
            }
            lastPlanKey = key;
        } else if (!layout) {
            render(els.plan, h('p', { class: 'empty' }, state.check.status === 'error' ? 'Fix the error to see the geometry.' : 'Checking geometry…'));
            planSvg = null;
            lastPlanKey = '';
        }
        els.plan.classList.toggle('stale', state.check.status === 'error');
        highlightPlan(planSvg, activeTags());
    } else {
        getStack().then((s) => {
            s.setActive(state.stage !== 'welcome' && state.ui.view === 'stack');
            const useSolid = (state.stage === 'generate' || state.stage === 'build') && state.generation.solidsLoaded;
            s.setMode(useSolid ? 'solid' : 'wire');
            if (!useSolid && layout && layout !== lastWireLayout) {
                s.setWireframe(layout, state.check.lastValid || state.values);
                lastWireLayout = layout;
            }
            s.setHighlight(activeTags());
        });
    }

    // Status badges
    const badges = [];
    const c = state.check;
    if (state.stage === 'design' || view === 'plan') {
        if (c.status === 'checking') badges.push(h('span', { class: 'badge busy' }, h('span', { class: 'dot' }), 'Checking geometry…'));
        if (c.status === 'error' && layout) badges.push(h('span', { class: 'badge error' }, h('span', { class: 'dot' }), 'Showing the last valid geometry'));
    }
    if (view === 'stack' && solid && state.generation.hash !== store.designHash()) {
        badges.push(h('span', { class: 'badge warn' }, h('span', { class: 'dot' }), 'Parts are from an earlier version of the design'));
    }
    if (view === 'stack' && !solid && state.stage !== 'design' && state.generation.status !== 'running') {
        badges.push(h('span', { class: 'badge' }, 'Wireframe preview · generate to see the real parts'));
    }
    render(els.status, badges);

    // Legend
    const legend = [];
    if (view === 'plan' && layout) {
        const stream = streamFor(state.ui.planLayer, arch);
        if (stream) legend.push(h('span', {}, h('span', { class: 'sw', style: { background: `var(--${stream === 'electrode' ? 'flow-electrode' : stream})` } }), streamLabel(stream)));
        if (state.ui.planLayer === 'frame' && arch === 'battery') legend.push(h('span', {}, h('span', { class: 'sw', style: { background: 'var(--catholyte)' } }), 'Catholyte ports'));
        legend.push(h('span', {}, h('span', { class: 'sw', style: { background: 'var(--highlight)' } }), 'Field you are editing'));
        legend.push(h('span', { class: 'dims' }, `${layout.plate_x} × ${layout.plate_y} mm`));
    } else if (view === 'stack') {
        legend.push(h('span', {}, 'Drag to orbit · right-drag to pan · scroll to zoom'));
    }
    render(els.legend, legend);

    // Overlay while generating
    if (state.generation.status === 'running' && state.stage !== 'design') {
        els.overlay.hidden = false;
        render(els.overlay, h('div', { class: 'progress-card', role: 'status' },
            h('h3', {}, 'Generating your stack'),
            h('p', {}, 'Every part is being built and exported. The preview appears here when it is done.'),
            h('div', { class: 'bar' })));
    } else {
        els.overlay.hidden = true;
    }
}

on('check', () => { updateViewer(); updateHeader(); });
on('values', () => { if (state.ui.view === 'stack') updateViewer(); });
on('ui', (patch) => {
    if ('focusKey' in patch && patch.focusKey) {
        const layer = state.byKey[patch.focusKey]?.layer;
        if (layer && layer !== state.ui.planLayer && layersFor(state.values.cell_architecture).some((l) => l.id === layer)) {
            state.ui.planLayer = layer;
            updateViewer();
            return;
        }
    }
    highlightPlan(planSvg, activeTags());
    stack?.setHighlight(activeTags());
});

document.querySelectorAll('[data-view]').forEach((b) => b.addEventListener('click', () => {
    state.ui.view = b.dataset.view;
    updateViewer();
}));

els.explodeRange.addEventListener('input', (e) => {
    state.ui.explode = Number(e.target.value);
    els.explodeOut.textContent = `${state.ui.explode} mm`;
    stack?.setExplode(state.ui.explode);
});

// ── Tools ───────────────────────────────────────────────────────────────────

async function copyLink() {
    const url = store.shareURL();
    try {
        await navigator.clipboard.writeText(url);
        toast('Link copied. Anyone who opens it gets this exact design.');
    } catch {
        prompt('Copy this link:', url);
    }
}

els.toolRecipes.addEventListener('click', () => openRecipes());
els.toolJSON.addEventListener('click', () => openJSON({ importOnly: state.stage === 'welcome' }));
els.toolLink.addEventListener('click', copyLink);
$('#brand').addEventListener('click', () => setStage('welcome'));

document.addEventListener('keydown', (e) => {
    if (state.stage !== 'build' || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.target.closest('input, textarea, select, dialog')) return;
    if (e.key === 'ArrowRight' || e.key === 'ArrowLeft') {
        const go = els.panel._buildGo;
        if (go) { e.preventDefault(); go(els.panel._buildIndex + (e.key === 'ArrowRight' ? 1 : -1)); }
    }
});

// ── Welcome handlers ────────────────────────────────────────────────────────

function enterDesign() {
    state.ui.view = 'plan';
    state.ui.planLayer = 'frame';
    if (state.stage === 'design') { renderDesignPanel(); updateViewer(); updateHeader(); }
    else setStage('design');
}

const welcomeHandlers = {
    onStartArchitecture: (a) => {
        if (a.preset) store.loadPreset(a.preset, `New ${a.count}-stream cell`);
        else store.loadDesign({}, { name: 'New flow battery' });
        enterDesign();
    },
    onStartPreset: (slug) => {
        store.loadPreset(slug);
        enterDesign();
    },
    onResume: () => {
        const saved = store.savedDesign();
        if (saved) store.restoreSaved(saved);
        enterDesign();
    },
    onImport: () => openJSON({ importOnly: true }),
};

// ── Boot ────────────────────────────────────────────────────────────────────

function handleEntry() {
    const params = new URLSearchParams(location.search);
    const shared = store.parseShareFragment(location.hash);
    const preset = params.get('preset');
    const focus = params.get('focus');
    const recipe = params.get('recipe');
    const stage = params.get('stage');
    const saved = store.savedDesign();
    const wantsApp = shared || preset || focus || recipe || stage;

    if (shared) {
        store.loadDesign(shared.values, { name: shared.name || 'Shared design' });
    } else if (preset && store.presetBySlug(preset)) {
        store.loadPreset(preset);
    } else if (saved) {
        store.restoreSaved(saved);
    } else if (wantsApp) {
        store.loadPreset('fbrc-large-format');
    }

    if (location.search || location.hash) history.replaceState(null, '', location.pathname);

    if (!wantsApp && !saved) { setStage('welcome'); return; }
    if (stage === 'build') {
        state.ui.buildStep = 0;
        setStage('build');
        return;
    }
    enterDesign();
    if (focus) {
        requestAnimationFrame(() => {
            if (!focusField(focus, { openHelp: true })) toast(`“${focus}” isn't shown for this cell architecture.`);
        });
    }
    if (recipe) openRecipes(recipe);
}

async function boot() {
    try {
        const [schema, presets, recipes] = await Promise.all([
            getJSON('/api/schema'), getJSON('/api/presets'), getJSON('/api/recipes'),
        ]);
        store.initData(schema, presets, recipes);
    } catch (err) {
        console.error(err);
        render($('#main'), h('div', { class: 'welcome' }, h('div', { class: 'welcome-inner' },
            h('div', { class: 'callout error' },
                h('span', { class: 'eyebrow' }, 'Could not start'),
                h('p', {}, 'The designer could not load its parameter data from the server. Check that the server is running, then reload the page.')))));
        return;
    }

    initForm(els.panel, {
        generate: () => (state.generation.status === 'done' && state.generation.hash === store.designHash() ? setStage('generate') : startGeneration()),
        toast,
        undo: () => { const label = store.undo(); if (label) toast(`Undid “${label}”.`); },
    });
    initDiagnostics($('#diagnostics'), {
        onGoToField: (key) => {
            if (state.stage !== 'design') setStage('design');
            state.ui.view = 'plan';
            updateViewer();
            requestAnimationFrame(() => focusField(key));
        },
    });
    initRecipes($('#recipes-drawer'), { applied: () => { if (state.stage !== 'design') setStage('design'); } });
    initJSONDialog($('#json-dialog'), { imported: enterDesign });

    handleEntry();
}

boot();
