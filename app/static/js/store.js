// Design state, change tracking, persistence and undo.
//
// Components subscribe to topics with `on(topic, fn)`:
//   design      a new design was loaded (preset, import, share link): re-render everything
//   values      one or more parameter values (or drafts/errors) changed
//   check       the live geometry check started or finished
//   generation  the 3D generation started or finished
//   stage       welcome / design / generate / build changed
//   ui          view, plan layer, explode, focus, hover, open groups changed

const STORAGE_KEY = 'buildabatt.design.v1';

const listeners = new Map();

export function on(topic, fn) {
    if (!listeners.has(topic)) listeners.set(topic, new Set());
    listeners.get(topic).add(fn);
    return () => listeners.get(topic).delete(fn);
}

export function emit(topic, detail = {}) {
    for (const fn of listeners.get(topic) || []) fn(detail);
}

export const state = {
    params: [],
    byKey: {},
    groups: [],
    renamed: {},
    presets: [],
    recipes: { recipes: [], operations: {} },

    values: {},
    drafts: {},        // raw text of fields that don't parse yet
    fieldErrors: {},   // key -> message for those fields
    baseline: { name: 'Untitled design', values: {} },

    stage: null,   // set on boot: welcome, design, generate or build
    check: { status: 'idle', layout: null, warnings: [], error: null, suspect: null, hash: null },
    generation: { status: 'idle', sessionId: null, files: [], warnings: [], error: null, hash: null },
    ui: {
        view: 'plan',
        planLayer: 'frame',
        explode: 8,
        focusKey: null,
        hoverKey: null,
        lastEdited: null,
        openGroups: new Set(),
        openHelp: new Set(),
        buildStep: 0,
    },
    undoStack: [],
};

// ── Schema ──────────────────────────────────────────────────────────────────

export function initData(schema, presets, recipes) {
    state.params = schema.parameters;
    state.byKey = Object.fromEntries(schema.parameters.map((p) => [p.key, p]));
    state.groups = schema.groups;
    state.renamed = schema.renamed || {};
    state.presets = presets;
    state.recipes = recipes;
}

export function defaults() {
    const out = {};
    for (const p of state.params) out[p.key] = p.default;
    return out;
}

export function presetBySlug(slug) {
    return state.presets.find((p) => p.slug === slug);
}

// ── Visibility ──────────────────────────────────────────────────────────────

function conditionHolds(cond, values = state.values) {
    if (!cond) return true;
    return Object.entries(cond).every(([key, allowed]) => allowed.includes(values[key]));
}

export function isVisible(param, values = state.values) {
    if (param.hidden) return false;
    const group = state.groups.find((g) => g.id === param.group);
    if (group && !conditionHolds(group.show_if, values)) return false;
    return conditionHolds(param.show_if, values);
}

export function groupVisible(group, values = state.values) {
    return conditionHolds(group.show_if, values);
}

export function groupLabel(group, values = state.values) {
    for (const [key, map] of Object.entries(group.label_by || {})) {
        if (map[values[key]]) return map[values[key]];
    }
    return group.label;
}

export function isMirrored(param) {
    return Boolean(param.mirrors) && state.values.mirror_concentrate_settings === true;
}

// ── Values ──────────────────────────────────────────────────────────────────

export function parseValue(param, raw) {
    if (param.type === 'bool') return { value: Boolean(raw) };
    if (param.type === 'str') return { value: String(raw) };
    const text = String(raw).trim().replace(',', '.');
    if (text === '') return { error: 'Enter a number.' };
    const num = Number(text);
    if (!Number.isFinite(num)) return { error: 'Enter a number.' };
    if (param.type === 'int' && !Number.isInteger(num)) return { error: 'Enter a whole number.' };
    if (param.min !== undefined && num < param.min) return { error: `Must be at least ${param.min}${param.unit && param.unit.length < 4 ? ' ' + param.unit : ''}.` };
    if (param.max !== undefined && num > param.max) return { error: `Must be at most ${param.max}${param.unit && param.unit.length < 4 ? ' ' + param.unit : ''}.` };
    return { value: num };
}

function syncMirror() {
    if (state.values.mirror_concentrate_settings !== true) return;
    for (const p of state.params) {
        if (p.mirrors) state.values[p.key] = state.values[p.mirrors];
    }
}

/** Set a value from user input. Invalid text is kept as a draft with an error. */
export function setValue(key, raw) {
    const param = state.byKey[key];
    if (!param) return;
    const parsed = parseValue(param, raw);
    if (parsed.error) {
        state.drafts[key] = String(raw);
        state.fieldErrors[key] = parsed.error;
        emit('values', { keys: [key], invalid: true });
        return;
    }
    delete state.drafts[key];
    delete state.fieldErrors[key];
    state.values[key] = parsed.value;
    state.ui.lastEdited = key;
    syncMirror();
    persist();
    emit('values', { keys: [key] });
}

/** Set several values at once (recipes, undo). Values are already typed. */
export function setValues(patch, { snapshotLabel } = {}) {
    if (snapshotLabel) snapshot(snapshotLabel);
    for (const [key, value] of Object.entries(patch)) {
        state.values[key] = value;
        delete state.drafts[key];
        delete state.fieldErrors[key];
    }
    syncMirror();
    persist();
    emit('values', { keys: Object.keys(patch), bulk: true });
}

/**
 * Load a design from a {key: value} object. Former names are mapped, unknown
 * keys are dropped and returned so the caller can report them.
 */
export function loadDesign(input, { name = 'Untitled design', baselineValues } = {}) {
    const values = defaults();
    const unknown = [];
    const renamed = [];
    for (const [rawKey, value] of Object.entries(input || {})) {
        const key = state.renamed[rawKey] || rawKey;
        if (key !== rawKey) renamed.push([rawKey, key]);
        if (!(key in state.byKey)) { unknown.push(rawKey); continue; }
        if (value === null || value === undefined) continue;
        values[key] = value;
    }
    // A file that sets the diluate stream differently from the concentrate stream
    // was exported with mirroring off.
    if (!('mirror_concentrate_settings' in (input || {}))) {
        const differs = state.params.some((p) => p.mirrors && input && p.key in input && input[p.key] !== values[p.mirrors]);
        values.mirror_concentrate_settings = !differs;
    }
    state.values = values;
    state.drafts = {};
    state.fieldErrors = {};
    syncMirror();
    state.baseline = { name, values: { ...(baselineValues || state.values) } };
    state.undoStack = [];
    state.ui.lastEdited = null;
    state.ui.openHelp = new Set();
    state.generation = { status: 'idle', sessionId: null, files: [], warnings: [], error: null, hash: null };
    persist();
    emit('design');
    emit('values', { keys: Object.keys(values), bulk: true });
    emit('generation');
    return { unknown, renamed };
}

export function loadPreset(slug, nameOverride) {
    const preset = presetBySlug(slug);
    if (!preset) return null;
    loadDesign(preset.parameters, { name: nameOverride || preset.name });
    return preset;
}

/** The JSON sent to the API: every model field, with mirrored values copied. */
export function payload() {
    const out = {};
    for (const p of state.params) {
        if (p.ui_only) continue;
        out[p.key] = state.values[p.key];
    }
    return out;
}

/** Payload plus UI-only keys: what "Export JSON" writes and what is persisted. */
export function exportJSON() {
    const out = payload();
    out.mirror_concentrate_settings = state.values.mirror_concentrate_settings;
    return out;
}

export function designHash() {
    return JSON.stringify(payload());
}

function same(a, b) {
    if (typeof a === 'number' && typeof b === 'number') return Math.abs(a - b) < 1e-9;
    return a === b;
}

export function isChanged(key) {
    return !same(state.values[key], state.baseline.values[key]);
}

export function changedKeys() {
    return state.params.filter((p) => !p.hidden && !p.ui_only && isVisible(p) && isChanged(p.key)).map((p) => p.key);
}

export function hasInvalidFields() {
    return Object.keys(state.fieldErrors).some((k) => isVisible(state.byKey[k]));
}

// ── Undo ────────────────────────────────────────────────────────────────────

export function snapshot(label) {
    state.undoStack.push({ label, values: { ...state.values } });
    if (state.undoStack.length > 30) state.undoStack.shift();
}

export function undo() {
    const last = state.undoStack.pop();
    if (!last) return null;
    state.values = last.values;
    state.drafts = {};
    state.fieldErrors = {};
    persist();
    emit('values', { keys: Object.keys(state.values), bulk: true });
    return last.label;
}

// ── Stage / UI ──────────────────────────────────────────────────────────────

export function setStage(stage) {
    if (state.stage === stage) return;
    state.stage = stage;
    emit('stage');
}

export function setUI(patch) {
    Object.assign(state.ui, patch);
    emit('ui', patch);
}

// ── Persistence and share links ─────────────────────────────────────────────

let persistTimer;
function persist() {
    clearTimeout(persistTimer);
    persistTimer = setTimeout(() => {
        try {
            localStorage.setItem(STORAGE_KEY, JSON.stringify({
                values: exportJSON(),
                baseline: state.baseline,
                savedAt: new Date().toISOString(),
            }));
        } catch { /* storage unavailable: the design just isn't remembered */ }
    }, 300);
}

export function savedDesign() {
    try {
        const raw = localStorage.getItem(STORAGE_KEY);
        return raw ? JSON.parse(raw) : null;
    } catch {
        return null;
    }
}

export function restoreSaved(saved) {
    loadDesign(saved.values, { name: saved.baseline?.name || 'Untitled design', baselineValues: null });
    if (saved.baseline?.values) state.baseline = saved.baseline;
    emit('values', { keys: [], bulk: true });
}

function toBase64Url(text) {
    const bytes = new TextEncoder().encode(text);
    let bin = '';
    bytes.forEach((b) => { bin += String.fromCharCode(b); });
    return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function fromBase64Url(text) {
    const b64 = text.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((text.length + 3) % 4);
    const bin = atob(b64);
    return new TextDecoder().decode(Uint8Array.from(bin, (c) => c.charCodeAt(0)));
}

/** Only values that differ from the defaults, to keep links short. */
export function shareFragment() {
    const d = defaults();
    const diff = {};
    for (const [k, v] of Object.entries(exportJSON())) {
        if (!same(v, d[k])) diff[k] = v;
    }
    diff._name = state.baseline.name;
    return 'design=' + toBase64Url(JSON.stringify(diff));
}

export function shareURL(path = '/') {
    return `${location.origin}${path}#${shareFragment()}`;
}

export function parseShareFragment(hash) {
    const match = /(?:^#|&)design=([^&]+)/.exec(hash || '');
    if (!match) return null;
    try {
        const data = JSON.parse(fromBase64Url(match[1]));
        const name = data._name;
        delete data._name;
        return { values: data, name };
    } catch {
        return null;
    }
}
