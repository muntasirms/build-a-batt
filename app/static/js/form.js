// The Design stage panel: architecture switch, spec strip, Essentials, and the
// collapsible advanced groups, all generated from /api/schema.

import { h, render, icon, fmt } from './dom.js';
import {
    state, emit, on, setValue, setValues, setUI, isVisible, groupVisible, groupLabel, isMirrored,
    isChanged, changedKeys, hasInvalidFields, designHash, snapshot,
} from './store.js';
import { assemblySequence } from './assembly.js';

const updaters = new Map();   // key -> () => void, refreshes one field in place
let panelEl = null;
let visibleSignature = '';
let actions = {};

const STREAM_COLOR = { middle: 'var(--concentrate)', diluate: 'var(--diluate)' };

export function initForm(panel, handlers) {
    panelEl = panel;
    actions = handlers;
    on('values', () => { if (state.stage === 'design') refresh(); });
    on('check', () => { if (state.stage === 'design') refresh(); });
    on('generation', () => { if (state.stage === 'design') refreshFooter(); });
}

function signature() {
    return state.params.filter((p) => isVisible(p)).map((p) => p.key).join(',') + '|' + state.values.cell_architecture;
}

export function renderDesignPanel() {
    updaters.clear();
    visibleSignature = signature();
    const scrollTop = panelEl.querySelector('.panel-scroll')?.scrollTop || 0;
    const focusedKey = document.activeElement?.dataset?.key;

    const scroll = h('div', { class: 'panel-scroll' },
        baselineRow(),
        architectureSwitch(),
        specStrip(),
        essentials(),
        advancedGroups(),
    );
    render(panelEl, scroll, footer());
    scroll.scrollTop = scrollTop;
    if (focusedKey) panelEl.querySelector(`[data-key="${focusedKey}"]`)?.focus();
    refresh();
}

function refresh() {
    if (!panelEl) return;
    if (signature() !== visibleSignature) { renderDesignPanel(); return; }
    for (const update of updaters.values()) update();
    refreshFooter();
}

// ── Top of the panel ────────────────────────────────────────────────────────

function baselineRow() {
    const el = h('div', { class: 'section-head' });
    const update = () => {
        const n = changedKeys().length;
        render(el,
            h('span', { class: 'subtle', style: { fontSize: '12.5px' } },
                'Based on ', h('strong', { style: { color: 'var(--text-2)', fontWeight: '600' } }, state.baseline.name),
                n ? ` · ${n} change${n === 1 ? '' : 's'}` : ''),
            n ? h('button', {
                type: 'button', class: 'link-btn', style: { fontSize: '12.5px' },
                onClick: () => {
                    const restore = {};
                    for (const p of state.params) restore[p.key] = state.baseline.values[p.key];
                    setValues(restore, { snapshotLabel: 'Reset' });
                    actions.toast?.('Reset to ' + state.baseline.name, { label: 'Undo', icon: 'undo', run: actions.undo });
                },
            }, 'Reset') : null);
    };
    updaters.set('_baseline', update);
    return el;
}

function architectureSwitch() {
    const p = state.byKey.cell_architecture;
    const group = h('div', { class: 'arch', role: 'group', 'aria-label': p.label });
    const buttons = p.options.map((o) => h('button', {
        type: 'button',
        'aria-pressed': String(state.values.cell_architecture === o.value),
        onClick: () => {
            if (state.values.cell_architecture === o.value) return;
            snapshot('Architecture change');
            setValue('cell_architecture', o.value);
        },
        onMouseenter: () => setUI({ hoverKey: 'cell_architecture' }),
        onMouseleave: () => setUI({ hoverKey: null }),
    }, o.label, h('small', {}, o.detail)));
    group.append(...buttons);
    updaters.set('cell_architecture', () => {
        p.options.forEach((o, i) => buttons[i].setAttribute('aria-pressed', String(state.values.cell_architecture === o.value)));
    });
    return h('div', { class: 'fields' },
        h('div', { class: 'section-head' },
            h('span', { class: 'eyebrow' }, 'Cell architecture'),
            infoButton('cell_architecture')),
        helpBox('cell_architecture'),
        group);
}

function specStrip() {
    const area = h('dd', {});
    const total = h('dd', {});
    const layers = h('dd', {});
    updaters.set('_specs', () => {
        const v = state.values;
        const a = (v.electrode_x * v.electrode_y) / 100;
        area.textContent = Number.isFinite(a) ? `${fmt(a, 1)} cm²` : '–';
        const t = a * (v.num_cells || 1);
        total.textContent = Number.isFinite(t) ? `${fmt(t, 0)} cm²` : '–';
        layers.textContent = String(assemblySequence(v).length);
    });
    return h('dl', { class: 'specs' },
        h('div', {}, h('dt', {}, 'Area per cell'), area),
        h('div', {}, h('dt', {}, 'Total area'), total),
        h('div', {}, h('dt', {}, 'Layers'), layers));
}

// ── Field building ──────────────────────────────────────────────────────────

function paramsIn(groupId) {
    return state.params.filter((p) => p.group === groupId && isVisible(p));
}

/** Group consecutive params sharing a `pair` id into one row. */
function chunk(params) {
    const out = [];
    for (const p of params) {
        const last = out[out.length - 1];
        if (p.pair && last && Array.isArray(last) && last[0].pair === p.pair) last.push(p);
        else out.push(p.pair ? [p] : p);
    }
    return out;
}

function fieldsFor(params) {
    return chunk(params).map((item) => (Array.isArray(item) ? pairField(item) : singleField(item)));
}

function essentials() {
    return h('section', { class: 'fields', 'aria-labelledby': 'ess-h' },
        h('div', { class: 'section-head' },
            h('h2', { id: 'ess-h' }, 'Essentials'),
            h('span', { class: 'subtle' }, 'These set most of the design')),
        fieldsFor(paramsIn('essentials')));
}

function advancedGroups() {
    const groups = state.groups.filter((g) => g.id !== 'essentials' && groupVisible(g));
    return h('div', { class: 'groups' }, groups.map(groupView));
}

function groupView(group) {
    const params = paramsIn(group.id);
    const countEl = h('span', { class: 'n-changed' });
    const details = h('details', {
        class: 'group',
        open: state.ui.openGroups.has(group.id),
        dataset: { group: group.id },
        onToggle: (e) => {
            if (e.target.open) state.ui.openGroups.add(group.id);
            else state.ui.openGroups.delete(group.id);
        },
    },
    h('summary', {},
        h('span', {},
            STREAM_COLOR[group.id] ? h('span', { class: 'stream-dot', style: { background: STREAM_COLOR[group.id] }, 'aria-hidden': 'true' }) : null,
            groupLabel(group)),
        h('span', { class: 'meta' }, countEl, `${params.length} field${params.length === 1 ? '' : 's'}`, icon('chevron', 'chev'))),
    h('div', { class: 'group-body' },
        group.description ? h('p', { class: 'desc' }, group.description) : null,
        fieldsFor(params),
        group.id === 'flow' ? serpentineReadout() : null));
    updaters.set(`_group_${group.id}`, () => {
        const n = params.filter((p) => !p.ui_only && isChanged(p.key)).length;
        countEl.textContent = n ? `${n} changed` : '';
    });
    return details;
}

function infoButton(key, labelText) {
    const p = state.byKey[key];
    const btn = h('button', {
        type: 'button', class: 'info-btn',
        'aria-label': `About ${labelText || p.label}`,
        'aria-expanded': String(state.ui.openHelp.has(key)),
        onClick: () => {
            if (state.ui.openHelp.has(key)) state.ui.openHelp.delete(key);
            else state.ui.openHelp.add(key);
            refresh();
        },
    }, 'i');
    const prev = updaters.get(`_info_${key}`);
    updaters.set(`_info_${key}`, () => { prev?.(); btn.setAttribute('aria-expanded', String(state.ui.openHelp.has(key))); });
    return btn;
}

function helpBox(key, toggleKey = key) {
    const p = state.byKey[key];
    const box = h('div', { class: 'help', id: `help-${key}` },
        h('span', {}, p.help),
        p.formerly ? h('span', { class: 'formerly' }, 'Called ', h('span', { class: 'code-inline' }, p.formerly), ' in older build files; those still load.') : null,
        h('a', { href: `/docs/parameters/#${key}`, target: '_blank', rel: 'noopener' }, 'More in the parameter reference'));
    const prev = updaters.get(`_help_${key}`);
    updaters.set(`_help_${key}`, () => { prev?.(); box.hidden = !state.ui.openHelp.has(toggleKey); });
    box.hidden = !state.ui.openHelp.has(toggleKey);
    return box;
}

function bindHover(el, key) {
    el.addEventListener('mouseenter', () => setUI({ hoverKey: key }));
    el.addEventListener('mouseleave', () => setUI({ hoverKey: null }));
}

function bindFocus(input, key) {
    input.dataset.key = key;
    input.addEventListener('focus', () => setUI({ focusKey: key }));
    input.addEventListener('blur', () => setUI({ focusKey: null }));
}

function displayValue(key) {
    if (key in state.drafts) return state.drafts[key];
    const v = state.values[key];
    return v === null || v === undefined ? '' : String(v);
}

function numberInput(p, { prefix } = {}) {
    const input = h('input', {
        type: 'number', inputmode: 'decimal', step: p.step ?? 'any',
        min: p.min, max: p.max,
        id: `f-${p.key}`,
        'aria-label': p.pair ? p.label : null,
        'aria-describedby': `help-${p.key} err-${p.key}`,
        value: displayValue(p.key),
        onInput: (e) => setValue(p.key, e.target.value),
    });
    bindFocus(input, p.key);
    const wrap = h('label', { class: 'input' },
        prefix ? h('span', { class: 'affix' }, prefix) : null,
        input,
        p.unit && p.control !== 'stepper' ? h('span', { class: 'affix' }, p.unit) : null);
    return { wrap, input };
}

function stepperInput(p) {
    const input = h('input', {
        type: 'number', inputmode: 'numeric', step: 1, min: p.min, max: p.max,
        id: `f-${p.key}`, value: displayValue(p.key),
        'aria-describedby': `help-${p.key} err-${p.key}`,
        onInput: (e) => setValue(p.key, e.target.value),
    });
    bindFocus(input, p.key);
    const bump = (d) => {
        const cur = Number(state.values[p.key]) || 0;
        const next = Math.min(p.max ?? Infinity, Math.max(p.min ?? -Infinity, cur + d));
        setValue(p.key, next);
    };
    const wrap = h('div', { class: 'input stepper-input' },
        h('button', { type: 'button', 'aria-label': `Fewer ${p.label.toLowerCase()}`, onClick: () => bump(-1) }, '−'),
        input,
        h('button', { type: 'button', 'aria-label': `More ${p.label.toLowerCase()}`, onClick: () => bump(1) }, '+'));
    return { wrap, input };
}

function selectInput(p) {
    const input = h('select', {
        id: `f-${p.key}`, value: String(state.values[p.key]),
        'aria-describedby': `help-${p.key}`,
        onChange: (e) => setValue(p.key, e.target.value),
    }, p.options.map((o) => h('option', { value: o.value }, o.label)));
    bindFocus(input, p.key);
    return { wrap: h('label', { class: 'input' }, input), input };
}

function errorBox(keys) {
    const box = h('div', { class: 'field-error', role: 'alert', id: `err-${keys[0]}` });
    const update = () => {
        const messages = [];
        for (const key of keys) {
            if (state.fieldErrors[key]) messages.push(h('span', {}, state.fieldErrors[key]));
        }
        const c = state.check;
        const suspect = c.status === 'error' && keys.includes(c.suspect) ? c.suspect : null;
        if (suspect && !messages.length) {
            const last = c.lastValid?.[suspect];
            messages.push(h('span', {}, 'The geometry check failed after this change. See Diagnostics for the details.'));
            if (last !== undefined && last !== state.values[suspect]) {
                messages.push(h('span', { class: 'actions' },
                    h('button', { type: 'button', class: 'link-btn', onClick: () => setValue(suspect, last) }, `Revert to ${fmt(last, 3)}`),
                    h('span', { class: 'subtle' }, 'The viewer shows the last valid geometry.')));
            }
        }
        render(box, messages);
        box.hidden = messages.length === 0;
    };
    return { box, update };
}

function labelRow(p, forId, labelText) {
    const badge = h('span', { class: 'changed-dot', hidden: true }, 'changed');
    const row = h('div', { class: 'label-row' },
        forId ? h('label', { for: forId }, labelText) : h('span', { class: 'label' }, labelText),
        infoButton(p.key, labelText),
        badge);
    return { row, badge };
}

function singleField(p) {
    if (p.control === 'toggle' || p.control === 'checkbox') return toggleField(p);

    let built;
    if (p.control === 'select') built = selectInput(p);
    else if (p.control === 'stepper') built = stepperInput(p);
    else built = numberInput(p);
    const { wrap, input } = built;

    const { row, badge } = labelRow(p, input.id, p.label);
    const { box, update: updateError } = errorBox([p.key]);
    const field = h('div', { class: 'field', dataset: { field: p.key } }, row, wrap, helpBox(p.key), box);
    bindHover(field, p.key);

    updaters.set(p.key, () => {
        if (document.activeElement !== input) {
            if (p.control === 'select') input.value = String(state.values[p.key]);
            else input.value = displayValue(p.key);
        }
        const mirrored = isMirrored(p);
        input.disabled = mirrored;
        wrap.classList.toggle('mirrored', mirrored);
        wrap.classList.toggle('invalid', Boolean(state.fieldErrors[p.key]) || (state.check.status === 'error' && state.check.suspect === p.key));
        badge.hidden = !isChanged(p.key) || p.ui_only;
        updateError();
    });
    return field;
}

function pairField(params) {
    const first = params[0];
    const built = params.map((p) => numberInput(p, { prefix: p.axis }));
    const { row, badge } = labelRow(first, built[0].input.id, first.pair_label);
    const { box, update: updateError } = errorBox(params.map((p) => p.key));
    // One info button opens the help for every field in the row; an X/Y pair
    // shares one explanation, so only the X text is shown.
    const helps = params.map((p, i) => (i === 0 || p.axis !== 'Y' ? helpBox(p.key, first.key) : null));
    const field = h('div', { class: 'field', dataset: { field: first.key } },
        row,
        h('div', { class: 'inputs', style: { '--cols': String(params.length) } }, built.map((b) => b.wrap)),
        helps, box);
    params.forEach((p, i) => {
        const wrap = built[i].wrap;
        wrap.addEventListener('mouseenter', () => setUI({ hoverKey: p.key }));
        wrap.addEventListener('mouseleave', () => setUI({ hoverKey: null }));
        updaters.set(p.key, () => {
            const input = built[i].input;
            if (document.activeElement !== input) input.value = displayValue(p.key);
            wrap.classList.toggle('invalid', Boolean(state.fieldErrors[p.key]) || (state.check.status === 'error' && state.check.suspect === p.key));
            badge.hidden = !params.some((q) => isChanged(q.key));
            if (i === params.length - 1) updateError();
        });
    });
    return field;
}

function toggleField(p) {
    const input = h('input', {
        type: 'checkbox', role: 'switch', id: `f-${p.key}`,
        checked: Boolean(state.values[p.key]),
        onChange: (e) => setValue(p.key, e.target.checked),
    });
    bindFocus(input, p.key);
    const field = h('div', { class: 'field', dataset: { field: p.key } },
        h('div', { class: 'toggle-row' },
            h('div', { class: 'label-row' }, h('label', { for: input.id }, p.label), infoButton(p.key)),
            h('span', { class: 'switch' }, input)),
        helpBox(p.key));
    bindHover(field, p.key);
    updaters.set(p.key, () => { input.checked = Boolean(state.values[p.key]); });
    return field;
}

function serpentineReadout() {
    const el = h('div', { class: 'readout', 'aria-live': 'polite' });
    updaters.set('_serpentine', () => {
        const v = state.values;
        el.hidden = v.trunk_geometry !== 'serpentine';
        if (el.hidden) return;
        const ex = v.electrode_x;
        const mw = v.manifold_max_width;
        const cw = v.serpentine_trunk_channel_width;
        const total = v.serpentine_trunk_total_length;
        const passes = Math.max(1, Math.ceil(total / ex));
        let radius = 0;
        let ok = ex > 0 && mw > 0 && cw > 0 && total > 0;
        if (ok && passes > 1) {
            const remaining = mw - passes * cw;
            ok = remaining >= 0;
            radius = remaining / (2 * (passes - 1));
        }
        const actual = passes * ex + (passes > 1 ? (passes - 1) * Math.PI * (radius + cw / 2) : 0);
        el.classList.toggle('bad', !ok);
        render(el,
            h('span', {}, h('small', {}, 'Passes'), ok ? String(passes) : '–'),
            h('span', {}, h('small', {}, 'Turn radius'), ok ? `${fmt(radius)} mm` : "won't fit"),
            h('span', {}, h('small', {}, 'Actual length'), ok ? `${fmt(actual, 1)} mm` : '–'));
    });
    return el;
}

// ── Footer: generate button and status ──────────────────────────────────────

let footerEls = null;

function footer() {
    const button = h('button', { type: 'button', class: 'btn btn-primary btn-lg btn-block', onClick: () => actions.generate?.() });
    const status = h('div', { class: 'status-line', 'aria-live': 'polite' });
    footerEls = { button, status };
    return h('div', { class: 'panel-footer' }, button, status);
}

export function footerState() {
    const c = state.check;
    const g = state.generation;
    const invalid = Object.keys(state.fieldErrors).filter((k) => isVisible(state.byKey[k])).length;
    const current = g.status === 'done' && g.hash === designHash();
    if (g.status === 'running') return { label: 'Generating…', disabled: true, text: 'Building every part. This can take a minute for large stacks.', tone: '' };
    if (invalid) return { label: 'Generate assembly', disabled: true, text: `Fix ${invalid} field${invalid === 1 ? '' : 's'} to continue`, tone: 'error' };
    if (c.status === 'error') return { label: 'Generate assembly', disabled: true, text: 'Fix the geometry error to generate', tone: 'error' };
    if (current) return { label: 'View generated stack', disabled: false, text: 'Generated parts are up to date', tone: 'ok', view: true };
    const warnings = (c.warnings || []).filter((w) => w.severity === 'warning').length;
    const label = g.status === 'done' ? 'Regenerate assembly' : 'Generate assembly';
    if (c.status === 'checking' || c.status === 'idle') return { label, disabled: false, text: 'Checking geometry…', tone: '' };
    if (warnings) return { label, disabled: false, text: `Geometry checked · ${warnings} warning${warnings === 1 ? '' : 's'} below`, tone: 'warn' };
    return { label, disabled: false, text: 'Geometry checks out', tone: 'ok' };
}

function refreshFooter() {
    if (!footerEls || !panelEl.contains(footerEls.button)) return;
    const s = footerState();
    footerEls.button.textContent = s.label;
    footerEls.button.disabled = s.disabled;
    footerEls.status.textContent = s.text;
    footerEls.status.className = `status-line ${s.tone}`;
}

// ── Focus a field from elsewhere (diagnostics, deep links) ──────────────────

export function focusField(key, { openHelp = false } = {}) {
    const p = state.byKey[key];
    if (!p || p.hidden) return false;
    if (!isVisible(p)) return false;
    if (p.group !== 'essentials' && p.group !== 'architecture') state.ui.openGroups.add(p.group);
    if (openHelp) state.ui.openHelp.add(key);
    renderDesignPanel();
    const fieldEl = panelEl.querySelector(`[data-field="${key}"]`) || panelEl.querySelector(`#f-${key}`)?.closest('.field');
    fieldEl?.scrollIntoView({ block: 'center', behavior: 'smooth' });
    const input = panelEl.querySelector(`#f-${key}`);
    input?.focus({ preventScroll: true });
    return true;
}

export { hasInvalidFields };
