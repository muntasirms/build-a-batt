// Diagnostics panel under the viewer: geometry errors and the structured
// warnings returned by /wireframe and /generate, each linked to its field.

import { h, render, fmt } from './dom.js';
import { state, on, isVisible } from './store.js';

let root;
let collapsed = false;
let userToggled = false;
let openDetails = new Set();
let goToField = () => {};

export function initDiagnostics(el, { onGoToField }) {
    root = el;
    goToField = onGoToField;
    for (const topic of ['check', 'generation', 'stage', 'values']) on(topic, update);
    update();
}

function label(key) {
    return state.byKey[key]?.label || key;
}

function fieldKeysFrom(params = {}) {
    const keys = [];
    for (const [k, v] of Object.entries(params)) {
        if (state.byKey[k]) keys.push(k);
        if ((k === 'parameter' || k === 'renamed_to' || k === 'suggestion') && typeof v === 'string' && state.byKey[v]) keys.push(v);
    }
    return [...new Set(keys)].filter((k) => isVisible(state.byKey[k]));
}

function formatParams(params) {
    return Object.entries(params || {}).map(([k, v]) => `${k} ${typeof v === 'number' ? fmt(v, 3) : JSON.stringify(v)}`).join(' · ');
}

function geometryItem(error, suspect, source) {
    const step = error.failed_step || 'an unknown step';
    const parts = [`The ${source} failed in `, h('span', { class: 'code-inline' }, step), '.'];
    if (error.exact_action) parts.push(` It stopped while trying to ${error.exact_action.replace(/^[A-Z]/, (c) => c.toLowerCase()).replace(/\.$/, '')}.`);
    // Validation errors carry a readable reason; CAD-kernel traces don't.
    const reason = (error.raw_exception || '').trim();
    if (reason && reason.length < 220 && !reason.includes('\n')) {
        const text = reason.replace(/^\w+Error:\s*/, '');
        parts.push(` ${text.charAt(0).toUpperCase()}${text.slice(1)}${text.endsWith('.') ? '' : '.'}`);
    }
    if (suspect && state.byKey[suspect]) {
        parts.push(` Most likely cause: your last change, ${label(suspect)} = ${fmt(state.values[suspect], 3)}.`);
    }
    const details = [
        `Failed step: ${step}`,
        error.method ? `Method: ${error.method}` : null,
        error.exact_action ? `Action: ${error.exact_action}` : null,
        Object.keys(error.step_parameters || {}).length ? `Step parameters:\n${Object.entries(error.step_parameters).map(([k, v]) => `  ${k} = ${v}`).join('\n')}` : null,
        Object.keys(error.exact_parameters || {}).length ? `Action parameters:\n${Object.entries(error.exact_parameters).map(([k, v]) => `  ${k} = ${v}`).join('\n')}` : null,
        error.raw_exception ? `Error:\n${error.raw_exception}` : null,
    ].filter(Boolean).join('\n\n');
    const keys = suspect ? [suspect] : fieldKeysFrom(error.step_parameters).slice(0, 1);
    return { id: 'geometry', severity: 'error', message: parts, meta: 'geometry_generation_failed', keys, details };
}

function warningItem(w, i) {
    const keys = fieldKeysFrom(w.parameters);
    return {
        id: `w${i}-${w.code}`,
        severity: w.severity === 'info' ? 'info' : 'warning',
        message: [w.message],
        meta: [w.code, w.step, formatParams(w.parameters)].filter(Boolean).join(' · '),
        keys,
        details: null,
    };
}

function items() {
    const out = [];
    const useGeneration = state.stage !== 'design' && state.generation.status !== 'idle';
    if (useGeneration) {
        const g = state.generation;
        if (g.status === 'error') {
            if (g.error?.kind === 'geometry') out.push(geometryItem(g.error.error, null, 'generation'));
            else if (g.error) out.push({ id: 'gen', severity: 'error', message: [g.error.message || 'Generation failed.'], meta: g.error.kind, keys: [], details: g.error.detail ? JSON.stringify(g.error.detail, null, 2) : null });
        }
        (g.warnings || []).forEach((w, i) => out.push(warningItem(w, i)));
        return out;
    }
    const c = state.check;
    if (c.status === 'error' && c.error) {
        if (c.error.kind === 'geometry') out.push(geometryItem(c.error.error, c.suspect, 'geometry check'));
        else if (c.error.kind === 'validation') {
            for (const [k, msg] of Object.entries(c.error.fieldErrors || {})) {
                out.push({ id: `v-${k}`, severity: 'error', message: [`${label(k)}: ${msg}`], meta: 'validation', keys: [k], details: null });
            }
        } else {
            out.push({ id: 'net', severity: 'error', message: [c.error.message || 'The check could not run.'], meta: c.error.kind, keys: [], details: null });
        }
    }
    (c.warnings || []).forEach((w, i) => out.push(warningItem(w, i)));
    return out;
}

function update() {
    if (!root) return;
    if (state.stage === 'welcome') { root.hidden = true; return; }
    root.hidden = false;
    const list = items();
    const counts = { error: 0, warning: 0, info: 0 };
    list.forEach((it) => { counts[it.severity] += 1; });
    const problems = counts.error + counts.warning;
    if (!userToggled) collapsed = list.length === 0;

    const chips = [];
    if (counts.error) chips.push(h('span', { class: 'count error' }, `${counts.error} error${counts.error === 1 ? '' : 's'}`));
    if (counts.warning) chips.push(h('span', { class: 'count warn' }, `${counts.warning} warning${counts.warning === 1 ? '' : 's'}`));
    if (counts.info) chips.push(h('span', { class: 'count info' }, `${counts.info} note${counts.info === 1 ? '' : 's'}`));
    if (!list.length) {
        const busy = state.check.status === 'checking' && state.stage === 'design';
        chips.push(h('span', { class: 'count ok' }, busy ? 'Checking…' : 'No problems found'));
    }

    const head = h('div', { class: 'diag-head' },
        h('h2', {}, 'Diagnostics', chips),
        list.length ? h('button', {
            type: 'button', class: 'btn btn-quiet btn-sm', 'aria-expanded': String(!collapsed),
            onClick: () => { collapsed = !collapsed; userToggled = true; update(); },
        }, collapsed ? 'Show' : 'Hide') : null);

    const body = !collapsed && list.length ? h('ul', { class: 'diag-list' }, list.map((it) => {
        const open = openDetails.has(it.id);
        const goKey = it.keys[0];
        return h('li', { class: 'diag-item' },
            h('span', { class: `sev ${it.severity}` }, it.severity === 'info' ? 'Note' : it.severity),
            h('div', { class: 'diag-body' },
                h('span', { class: 'diag-msg' }, it.message),
                it.meta ? h('span', { class: 'diag-meta' }, it.meta) : null),
            h('div', { class: 'diag-actions' },
                goKey ? h('button', { type: 'button', class: 'btn btn-sm', onClick: () => goToField(goKey) }, `Go to ${label(goKey)}`) : null,
                it.details ? h('button', {
                    type: 'button', class: 'btn btn-quiet btn-sm', 'aria-expanded': String(open),
                    onClick: () => { if (open) openDetails.delete(it.id); else openDetails.add(it.id); update(); },
                }, open ? 'Hide details' : 'Details') : null),
            it.details && open ? h('pre', { class: 'diag-details' }, it.details) : null);
    })) : null;

    render(root, head, body);
    root.dataset.problems = String(problems);
}

export function resetDiagnosticsToggle() { userToggled = false; }
