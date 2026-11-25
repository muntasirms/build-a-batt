// Fetch wrappers. Every call resolves to {ok: true, ...} or {ok: false, kind, ...};
// nothing here throws for an expected server response.

export async function getJSON(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`${url} returned ${res.status}`);
    return res.json();
}

async function readFailure(res) {
    let body = null;
    try { body = await res.json(); } catch { /* not JSON */ }
    if (res.status === 422 && body?.status === 'geometry_generation_failed') {
        return { ok: false, kind: 'geometry', error: body.error, warnings: body.warnings || [] };
    }
    if (res.status === 422 && Array.isArray(body?.detail)) {
        // Pydantic validation: [{loc: ['body', 'plate_x'], msg: '...'}]
        const fieldErrors = {};
        for (const d of body.detail) {
            const key = d.loc?.[d.loc.length - 1];
            if (typeof key === 'string') fieldErrors[key] = d.msg;
        }
        return { ok: false, kind: 'validation', fieldErrors };
    }
    return { ok: false, kind: 'server', message: `The server returned an error (${res.status}).`, detail: body };
}

async function post(url, payload, signal) {
    let res;
    try {
        res = await fetch(url, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
            signal,
        });
    } catch (err) {
        if (err.name === 'AbortError') return { ok: false, kind: 'aborted' };
        return { ok: false, kind: 'network', message: 'Could not reach the server. Check that it is running.' };
    }
    if (!res.ok) return readFailure(res);
    return { ok: true, body: await res.json() };
}

/** Fast, CAD-free check. Resolves to {ok, layout, warnings}. */
export async function checkDesign(payload, signal) {
    const r = await post('/wireframe', payload, signal);
    if (!r.ok) return r;
    const { warnings = [], ...layout } = r.body;
    return { ok: true, layout, warnings };
}

/** Full CAD generation. Resolves to {ok, sessionId, files, warnings}. */
export async function generateDesign(payload, signal) {
    const r = await post('/generate', payload, signal);
    if (!r.ok) return r;
    return { ok: true, sessionId: r.body.session_id, files: r.body.files || [], warnings: r.body.warnings || [] };
}

export const fileURL = (sessionId, file) => `/download/${sessionId}/${file}`;
export const zipURL = (sessionId) => `/download-zip/${sessionId}`;
