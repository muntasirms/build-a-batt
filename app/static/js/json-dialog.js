// JSON dialog: see, copy, download or import the design as build_parameters.json.

import { h, render, toast } from './dom.js';
import { state, exportJSON, loadDesign } from './store.js';

let dialog;
let onImported = () => {};

export function initJSONDialog(el, { imported }) {
    dialog = el;
    onImported = imported;
    dialog.addEventListener('click', (e) => { if (e.target === dialog) dialog.close(); });
}

export function openJSON({ importOnly = false } = {}) {
    const hasDesign = state.stage !== 'welcome' && !importOnly;
    const text = hasDesign ? JSON.stringify(exportJSON(), null, 4) : '';
    const area = h('textarea', {
        id: 'json-text', spellcheck: 'false', 'aria-label': 'Design JSON',
        placeholder: '{\n    "plate_x": 200,\n    "plate_y": 200,\n    "num_cells": 2\n}',
    });
    area.value = text;
    const error = h('p', { class: 'error-note', role: 'alert', hidden: true });
    const fileInput = h('input', {
        type: 'file', accept: '.json,application/json', hidden: true,
        onChange: async (e) => {
            const file = e.target.files?.[0];
            if (file) area.value = await file.text();
        },
    });

    const doImport = () => {
        let data;
        try {
            data = JSON.parse(area.value);
            if (!data || typeof data !== 'object' || Array.isArray(data)) throw new Error('not an object');
        } catch {
            error.textContent = 'That is not valid JSON. It should be one object of {"parameter": value} pairs.';
            error.hidden = false;
            return;
        }
        const result = loadDesign(data, { name: 'Imported design' });
        dialog.close();
        onImported();
        const notes = [];
        if (result.renamed.length) notes.push(`renamed: ${result.renamed.map(([a, b]) => `${a} → ${b}`).join(', ')}`);
        if (result.unknown.length) notes.push(`ignored unknown keys: ${result.unknown.join(', ')}`);
        toast(notes.length ? `Design imported (${notes.join('; ')}).` : 'Design imported.');
    };

    render(dialog,
        h('div', { class: 'drawer-head' },
            h('div', {},
                h('h2', { id: 'json-title' }, hasDesign ? 'Design JSON' : 'Import a design'),
                h('p', {}, hasDesign
                    ? 'This is your whole design as build_parameters.json. Share it, keep it with your results, or paste another design here and import it.'
                    : 'Paste a build_parameters.json, or choose the file. Every download includes one.')),
            h('button', { type: 'button', class: 'close-btn', 'aria-label': 'Close', onClick: () => dialog.close() }, '×')),
        h('div', { class: 'modal-body' },
            area,
            error,
            fileInput,
            h('div', { class: 'row' },
                h('button', { type: 'button', class: 'btn btn-primary', onClick: doImport }, 'Import'),
                h('button', { type: 'button', class: 'btn', onClick: () => fileInput.click() }, 'Choose file…'),
                hasDesign ? h('button', {
                    type: 'button', class: 'btn',
                    onClick: async () => {
                        try { await navigator.clipboard.writeText(area.value); toast('JSON copied.'); }
                        catch { area.select(); toast('Select-all done; press Ctrl+C to copy.'); }
                    },
                }, 'Copy') : null,
                hasDesign ? h('button', {
                    type: 'button', class: 'btn',
                    onClick: () => {
                        const blob = new Blob([area.value], { type: 'application/json' });
                        const a = h('a', { href: URL.createObjectURL(blob), download: 'build_parameters.json' });
                        document.body.append(a);
                        a.click();
                        a.remove();
                        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
                    },
                }, 'Download') : null),
            h('p', { class: 'note' }, 'Older parameter names still load. Unknown keys are ignored and listed after import.')));
    dialog.showModal();
    area.focus();
}
