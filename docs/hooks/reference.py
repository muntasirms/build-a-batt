"""
MkDocs hook: render the parameter reference and the design recipes from the same
JSON files the webapp reads (``buildabatt/data``), so the docs and the in-app help
never drift apart.

A page opts in with a marker comment:

    <!-- parameter-reference -->   (docs/parameters.md)
    <!-- recipes -->               (docs/recipes.md)
"""
from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[2] / "buildabatt" / "data"

ARCH_LABEL = {"battery": "battery (2-stream)", "fcdi_3": "FCDI 3-stream", "fcdi_4": "FCDI 4-stream"}
OP_TEXT = {
    "set": lambda c: f"set to {_val(c['value'])}",
    "scale": lambda c: f"× {c['by']}",
    "add": lambda c: f"{'+' if c['by'] >= 0 else '−'} {abs(c['by'])}",
    "at_least": lambda c: f"at least {_val(c['value'])}",
    "at_most": lambda c: f"at most {_val(c['value'])}",
}


def _read(name: str):
    with open(DATA / name, encoding="utf-8") as f:
        return json.load(f)


def _val(v) -> str:
    if isinstance(v, bool):
        return "on" if v else "off"
    if isinstance(v, str):
        return f"`{v}`"
    return f"{v:g}" if isinstance(v, float) else str(v)


def _defaults() -> dict:
    """Model defaults, if the package (and its CAD dependencies) can be imported."""
    try:
        from buildabatt.parameters import CellParameters
    except Exception:  # docs still build without the CAD stack installed
        return {}
    return {k: f.default for k, f in CellParameters.model_fields.items()}


def _condition(cond: dict, params: dict) -> str:
    """'in FCDI 3-stream or FCDI 4-stream cells', 'when Integrated hose barbs is on'."""
    parts = []
    for key, allowed in cond.items():
        if key == "cell_architecture":
            parts.append("in " + " or ".join(ARCH_LABEL.get(a, a) for a in allowed) + " cells")
        else:
            label = params.get(key, {}).get("label", key)
            parts.append(f"when {label} is {' or '.join(_val(a) for a in allowed)}")
    return " and ".join(parts)


def parameter_reference() -> str:
    info = _read("parameter_info.json")
    params = info["parameters"]
    defaults = _defaults()
    groups = [{"id": "architecture", "label": "Cell architecture", "description": ""}] + info["groups"]
    out = []
    for group in groups:
        keys = [k for k, p in params.items() if p["group"] == group["id"] and not p.get("hidden")]
        if not keys:
            continue
        out.append(f"## {group['label']}\n")
        if group.get("description"):
            out.append(f"{group['description']}\n")
        if group.get("show_if"):
            out.append(f"*Shown {_condition(group['show_if'], params)}.*\n")
        for key in keys:
            p = params[key]
            label = f"{p['pair_label']} {p['axis']}" if p.get("axis") in ("X", "Y") else p["label"]
            meta = [f"`{key}`"]
            if p.get("unit"):
                meta.append(p["unit"])
            default = defaults.get(key)
            if default is None and "ui_default" in p:
                meta.append(f"designer default {_val(p['ui_default'])} (inherits the electrode stream's value when omitted)")
            elif default is not None:
                meta.append(f"default {_val(default)}")
            if p.get("ui_only"):
                meta.append("designer setting, not written to the geometry")
            out.append(f"### {label} {{#{key}}}\n")
            out.append(" · ".join(meta) + "\n")
            out.append(f"{p['help']}\n")
            if p.get("options"):
                opts = ", ".join(f"`{o['value']}` ({o['label']}{', ' + o['detail'] if o.get('detail') else ''})" for o in p["options"])
                out.append(f"Options: {opts}.\n")
            if p.get("show_if"):
                out.append(f"*Used {_condition(p['show_if'], params)}.*\n")
            if p.get("formerly"):
                out.append(f"*Called `{p['formerly']}` in older build files; those still load.*\n")
            if not p.get("ui_only"):
                out.append(f"[Try it in the designer](/?focus={key}){{ .md-button }}\n")
    deprecated = [k for k, p in params.items() if p.get("hidden")]
    if deprecated:
        out.append("## Deprecated\n")
        out.append("These belong to finger patterns that are no longer offered. They are still accepted so older build files load.\n")
        out.append(", ".join(f"`{k}`" for k in deprecated) + "\n")
    return "\n".join(out)


def recipes() -> str:
    data = _read("recipes.json")
    params = _read("parameter_info.json")["parameters"]
    out = []
    for r in data["recipes"]:
        out.append(f"## {r['title']} {{#{r['id']}}}\n")
        out.append(f"*{r['tag']}*\n")
        out.append(f"{r['goal']}\n")
        out.append("| Field | Change | Why |")
        out.append("|---|---|---|")
        for c in r["changes"]:
            p = params.get(c["key"], {})
            label = p.get("label", c["key"])
            unit = f" {p['unit']}" if p.get("unit") and len(p["unit"]) <= 3 and c["op"] != "scale" else ""
            out.append(f"| [{label}](parameters.md#{c['key']}) | {OP_TEXT[c['op']](c)}{unit} | {c['why']} |")
        out.append("")
        out.append('!!! warning "Trade-off"')
        out.append(f"    {r['tradeoff']}\n")
        out.append(f"[Open this recipe in the designer](/?recipe={r['id']}){{ .md-button }}\n")
    return "\n".join(out)


def on_page_markdown(markdown: str, page, config, files):
    if "<!-- parameter-reference -->" in markdown:
        markdown = markdown.replace("<!-- parameter-reference -->", parameter_reference())
    if "<!-- recipes -->" in markdown:
        markdown = markdown.replace("<!-- recipes -->", recipes())
    return markdown
