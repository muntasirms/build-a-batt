// Recipes drawer: goals mapped to concrete parameter changes, shown against the
// current design and applied as one undoable step.

import { h, render, fmt, toast, icon } from './dom.js';
import { state, setValues, undo } from './store.js';

let dialog;
let selected = null;
let onApplied = () => {};

export function initRecipes(el, { applied }) {
    dialog = el;
    onApplied = applied;
    dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close(); });
}

function round(value, digits) {
    if (digits === undefined) return Math.round(value * 1000) / 1000;
    const k = 10 ** digits;
    return Math.round(value * k) / k;
}

/** The value a change would set, given the current design. */
export function targetValue(change, values = state.values) {
    const now = values[change.key];
    switch (change.op) {
        case 'set': return change.value;
        case 'scale': return round(now * change.by, change.round);
        case 'add': return round(now + change.by, change.round);
        case 'at_least': return Math.max(now, change.value);
        case 'at_most': return Math.min(now, change.value);
        default: return now;
    }
}

function show(value, key) {
    const p = state.byKey[key];
    if (p?.options) {
        const o = p.options.find((opt) => opt.value === value);
        if (!o) return String(value);
        return o.detail ? `${o.label} · ${o.detail}` : o.label;
    }
    if (typeof value === 'boolean') return value ? 'On' : 'Off';
    if (typeof value === 'number') return p?.unit && p.unit.length <= 3 ? `${fmt(value, 3)} ${p.unit}` : fmt(value, 3);
    return String(value);
}

export function openRecipes(id) {
    const recipes = state.recipes.recipes;
    selected = recipes.find((r) => r.id === id) || recipes.find((r) => r.id === selected?.id) || recipes[0];
    draw();
    if (!dialog.open) dialog.showModal();
}

function apply(recipe) {
    const patch = {};
    for (const c of recipe.changes) patch[c.key] = targetValue(c);
    setValues(patch, { snapshotLabel: recipe.title });
    dialog.close();
    onApplied(recipe);
    toast(`Applied “${recipe.title}”.`, {
        label: 'Undo', icon: 'undo',
        run: () => { const label = undo(); if (label) toast(`Undid “${label}”.`); },
    });
}

function draw() {
    const recipe = selected;
    const rows = recipe.changes.map((c) => {
        const now = state.values[c.key];
        const next = targetValue(c);
        const unchanged = JSON.stringify(now) === JSON.stringify(next);
        return h('tr', {},
            h('td', { class: 'k' }, state.byKey[c.key]?.label || c.key),
            h('td', { class: 'v now' }, show(now, c.key)),
            h('td', { class: unchanged ? 'v to same' : 'v to' }, unchanged ? 'no change' : show(next, c.key)),
            h('td', { class: 'why' }, c.why));
    });
    const pending = recipe.changes.filter((c) => JSON.stringify(state.values[c.key]) !== JSON.stringify(targetValue(c))).length;

    render(dialog,
        h('div', { class: 'drawer-head' },
            h('div', {},
                h('h2', { id: 'recipes-title' }, 'Design recipes'),
                h('p', {}, 'Pick a goal to see which fields move it, in which direction, and what you give up. Values are worked out from your current design and only change when you apply them.')),
            h('button', { type: 'button', class: 'close-btn', 'aria-label': 'Close recipes', onClick: () => dialog.close() }, '×')),
        h('div', { class: 'drawer-body' },
            h('nav', { class: 'recipe-nav', 'aria-label': 'Recipes' },
                state.recipes.recipes.map((r) => h('button', {
                    type: 'button', 'aria-pressed': String(r.id === recipe.id),
                    onClick: () => { selected = r; draw(); dialog.querySelector('.recipe-nav [aria-pressed="true"]')?.focus(); },
                }, h('strong', {}, r.title), h('span', {}, r.tag)))),
            h('section', { class: 'recipe-detail', 'aria-live': 'polite' },
                h('span', { class: 'eyebrow accent' }, recipe.tag),
                h('h3', {}, recipe.title),
                h('p', {}, recipe.goal),
                h('div', { class: 'table-wrap' },
                    h('table', { class: 'changes' },
                        h('thead', {}, h('tr', {}, h('th', {}, 'Field'), h('th', {}, 'Now'), h('th', {}, 'Try'), h('th', {}, 'Why'))),
                        h('tbody', {}, rows))),
                h('div', { class: 'tradeoff' }, h('strong', {}, 'Trade-off'), h('span', {}, recipe.tradeoff)),
                h('div', { class: 'row', style: { alignItems: 'center' } },
                    h('button', {
                        type: 'button', class: 'btn btn-primary', disabled: pending === 0,
                        onClick: () => apply(recipe),
                    }, pending === 0 ? 'Already applied' : `Apply ${pending} change${pending === 1 ? '' : 's'}`),
                    h('a', { class: 'btn btn-quiet', href: `/docs/recipes/#${recipe.id}`, target: '_blank', rel: 'noopener' }, 'Read more in the docs', icon('external'))),
                h('p', { class: 'subtle', style: { margin: 0, fontSize: '12.5px' } }, 'Applying is one undo step. The values are a starting point; the geometry check still runs.'))));
}
