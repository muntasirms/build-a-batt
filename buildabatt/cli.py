"""
Command-line interface.

    buildabatt defaults > my_cell.json            # starting-point parameter file
    buildabatt check my_cell.json                 # fast validation, no CAD
    buildabatt generate my_cell.json -o out/ --zip
    buildabatt generate my_cell.json --set plate_x=250 --set num_cells=4

Exit codes: 0 success, 1 invalid design / generation failed,
2 succeeded but produced warnings while running with ``--strict``.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from pydantic import ValidationError

from buildabatt._version import __version__

EXIT_OK, EXIT_FAILED, EXIT_STRICT_WARNINGS = 0, 1, 2


def _parse_value(raw: str) -> Any:
    try:
        return json.loads(raw)  # numbers, true/false, null, quoted strings
    except json.JSONDecodeError:
        return raw  # bare strings, e.g. --set manifold_type=tiled


def _load_source(path: str, overrides: List[str]) -> Dict[str, Any]:
    if path == "-":
        data = json.load(sys.stdin)
    else:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("Parameter JSON must be an object of {parameter: value} pairs.")
    for item in overrides:
        key, sep, raw = item.partition("=")
        if not sep or not key:
            raise ValueError(f"--set expects key=value, got {item!r}")
        data[key.strip()] = _parse_value(raw.strip())
    return data


def _log(msg: str = "", *, quiet_stdout: bool) -> None:
    print(msg, file=sys.stderr if quiet_stdout else sys.stdout, flush=True)


def _print_warnings(warnings, *, quiet_stdout: bool) -> None:
    if not warnings:
        _log("No generation warnings.", quiet_stdout=quiet_stdout)
        return
    _log(f"{len(warnings)} generation warning(s):", quiet_stdout=quiet_stdout)
    for w in warnings:
        _log(f"  - {w}", quiet_stdout=quiet_stdout)


def _strict_failed(args, warnings) -> bool:
    return args.strict and any(w.severity == "warning" for w in warnings)


def _report_failure(err: Exception, args) -> int:
    from buildabatt.geometry_exceptions import GeometryStepError

    payload: Dict[str, Any] = {"status": "failed"}
    if isinstance(err, GeometryStepError):
        payload["error"] = err.to_dict()
        payload["warnings"] = [w.to_dict() for w in err.warnings]
        lines = [f"Geometry generation failed during '{err.failed_step}':", f"  {err.raw_exception}"]
        if err.exact_action:
            lines.append(f"  at: {err.exact_action}")
        for k, v in (err.step_parameters or {}).items():
            lines.append(f"    {k} = {v}")
    elif isinstance(err, ValidationError):
        payload["error"] = {"raw_exception": "Invalid parameter values", "details": json.loads(err.json())}
        lines = ["Invalid parameter values:"] + [
            f"  {'.'.join(map(str, e['loc']))}: {e['msg']} (got {e.get('input')!r})" for e in err.errors()
        ]
    else:
        payload["error"] = {"raw_exception": f"{type(err).__name__}: {err}"}
        lines = [f"Error: {err}"]

    if args.json:
        print(json.dumps(payload, indent=2, default=str))
    print("\n".join(lines), file=sys.stderr)
    if isinstance(err, GeometryStepError) and err.warnings:
        _print_warnings(err.warnings, quiet_stdout=True)
    return EXIT_FAILED


def _cmd_defaults(args) -> int:
    from buildabatt.parameters import default_parameters

    text = json.dumps(default_parameters(), indent=4)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
        print(f"Wrote default parameters to {args.output}", file=sys.stderr)
    else:
        print(text)
    return EXIT_OK


def _cmd_check(args) -> int:
    from buildabatt.pipeline import check

    try:
        result = check(_load_source(args.params, args.set))
    except Exception as e:  # noqa: BLE001 - reported to the user, never swallowed
        return _report_failure(e, args)

    if args.json:
        print(json.dumps(result.to_dict(), indent=2, default=str))
    else:
        print("Design is valid (parameter and layout checks; CAD-kernel issues only appear in `generate`).")
    _print_warnings(result.warnings, quiet_stdout=args.json)
    return EXIT_STRICT_WARNINGS if _strict_failed(args, result.warnings) else EXIT_OK


def _default_output_dir(params_path: str) -> Path:
    stem = "buildabatt" if params_path == "-" else Path(params_path).stem
    return Path(f"{stem}_build")


def _cmd_generate(args) -> int:
    from buildabatt.pipeline import generate

    out = Path(args.output) if args.output else _default_output_dir(args.params)
    zip_path = out.with_suffix(".zip") if args.zip else None
    _log(f"Generating stack geometry into {out} ...", quiet_stdout=args.json)
    try:
        result = generate(_load_source(args.params, args.set), out, zip_path=zip_path)
    except Exception as e:  # noqa: BLE001
        return _report_failure(e, args)

    if args.json:
        print(json.dumps(result.to_dict(), indent=2, default=str))
    else:
        print(f"Wrote {len(result.files)} files to {result.output_dir}")
        if result.zip_path:
            print(f"Archive: {result.zip_path}")
        print(f"Report:  {result.report_path}")
    _print_warnings(result.warnings, quiet_stdout=args.json)
    return EXIT_STRICT_WARNINGS if _strict_failed(args, result.warnings) else EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="buildabatt",
        description="Generate manufacturable flow cell stacks from a JSON parameter file.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p):
        p.add_argument("params", help="Parameter JSON file (e.g. a webapp build_parameters.json), or '-' for stdin.")
        p.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                       help="Override one parameter; repeatable. Values are parsed as JSON when possible.")
        p.add_argument("--strict", action="store_true",
                       help="Exit with code 2 if any 'warning'-severity generation warning is raised.")
        p.add_argument("--json", action="store_true",
                       help="Print a machine-readable JSON summary (incl. warnings) to stdout.")

    p_gen = sub.add_parser("generate", help="Generate and export every part of the stack.")
    add_common(p_gen)
    p_gen.add_argument("-o", "--output", help="Output directory (default: <params name>_build).")
    p_gen.add_argument("--zip", action="store_true", help="Also write <output>.zip.")
    p_gen.set_defaults(func=_cmd_generate)

    p_check = sub.add_parser("check", help="Validate parameters and report warnings without running CAD.")
    add_common(p_check)
    p_check.set_defaults(func=_cmd_check)

    p_def = sub.add_parser("defaults", help="Print every parameter with its default value.")
    p_def.add_argument("-o", "--output", help="Write to this file instead of stdout.")
    p_def.set_defaults(func=_cmd_defaults)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
