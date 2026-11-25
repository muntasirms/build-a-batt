// Tiny DOM helpers. `h('div', {class: 'x', onClick: fn}, child, ...)` builds elements
// without innerHTML, so user-provided text is never parsed as markup.

const SVG_NS = 'http://www.w3.org/2000/svg';
const SVG_TAGS = new Set(['svg', 'g', 'path', 'rect', 'circle', 'line', 'polyline', 'polygon', 'text', 'title', 'defs', 'clipPath', 'tspan']);

function applyProps(el, props, isSvg) {
    for (const [key, value] of Object.entries(props || {})) {
        if (value === undefined || value === null || value === false) continue;
        if (key === 'class' || key === 'className') {
            el.setAttribute('class', Array.isArray(value) ? value.filter(Boolean).join(' ') : value);
        } else if (key === 'style' && typeof value === 'object') {
            for (const [prop, v] of Object.entries(value)) {
                if (prop.startsWith('--')) el.style.setProperty(prop, v);
                else el.style[prop] = v;
            }
        } else if (key === 'dataset') {
            Object.assign(el.dataset, value);
        } else if (key.startsWith('on') && typeof value === 'function') {
            el.addEventListener(key.slice(2).toLowerCase(), value);
        } else if (!isSvg && (key === 'value' || key === 'checked' || key === 'disabled' || key === 'open' || key === 'hidden' || key === 'selected')) {
            el[key] = value;
        } else if (value === true) {
            el.setAttribute(key, '');
        } else {
            el.setAttribute(key, String(value));
        }
    }
}

function append(el, children) {
    for (const child of children.flat(Infinity)) {
        if (child === null || child === undefined || child === false || child === true) continue;
        el.appendChild(child instanceof Node ? child : document.createTextNode(String(child)));
    }
}

export function h(tag, props = {}, ...children) {
    const isSvg = SVG_TAGS.has(tag);
    const el = isSvg ? document.createElementNS(SVG_NS, tag) : document.createElement(tag);
    applyProps(el, props, isSvg);
    append(el, children);
    // A <select>'s value can only be set once its options exist.
    if (tag === 'select' && props && props.value !== undefined) el.value = props.value;
    return el;
}

export function render(container, ...children) {
    container.replaceChildren();
    append(container, children);
    return container;
}

export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

const ICONS = {
    check: 'M3 8.5 L6.5 12 L13 4.5',
    chevron: 'M6 3.5 L10.5 8 L6 12.5',
    download: 'M8 2 V10.5 M4.5 7 L8 10.5 L11.5 7 M3 13.5 H13',
    external: 'M9.5 2.5 H13.5 V6.5 M13.5 2.5 L7.5 8.5 M11.5 9.5 V13.5 H2.5 V4.5 H6.5',
    arrowRight: 'M3 8 H13 M9 4 L13 8 L9 12',
    arrowLeft: 'M13 8 H3 M7 4 L3 8 L7 12',
    link: 'M6.5 9.5 L9.5 6.5 M7 4.5 L8.5 3 A2.5 2.5 0 0 1 13 7.5 L11.5 9 M9 11.5 L7.5 13 A2.5 2.5 0 0 1 3 8.5 L4.5 7',
    undo: 'M5.5 3.5 L2.5 6.5 L5.5 9.5 M2.5 6.5 H9.5 A3.5 3.5 0 0 1 9.5 13.5 H6',
    refresh: 'M13 3.5 V7 H9.5 M3 12.5 V9 H6.5 M12.6 7 A5 5 0 0 0 3.6 5.5 M3.4 9 A5 5 0 0 0 12.4 10.5',
};

export function icon(name, cls = 'icon') {
    return h('svg', { class: cls, viewBox: '0 0 16 16', 'aria-hidden': 'true', fill: 'none' },
        h('path', { d: ICONS[name], stroke: 'currentColor', 'stroke-width': '1.6', 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
}

export function debounce(fn, ms) {
    let t;
    const wrapped = (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
    wrapped.cancel = () => clearTimeout(t);
    return wrapped;
}

export function fmt(value, digits = 2) {
    if (typeof value !== 'number' || !Number.isFinite(value)) return String(value ?? '–');
    return String(Number(value.toFixed(digits)));
}

let toastTimer;
export function toast(message, action) {
    const el = $('#toast');
    const children = [h('span', {}, message)];
    if (action) {
        children.push(h('button', {
            type: 'button', class: 'btn btn-sm',
            onClick: () => { el.hidden = true; action.run(); },
        }, action.icon ? icon(action.icon) : null, action.label));
    }
    render(el, children);
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, action ? 8000 : 3500);
}
