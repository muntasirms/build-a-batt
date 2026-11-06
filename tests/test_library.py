import json
import warnings

import pytest

import buildabatt
from buildabatt.cli import main as cli_main
from buildabatt.diagnostics import GeometryWarning, collect_warnings, emit_warning


def codes(warnings_list):
    return [w.code for w in warnings_list]


# ── check(): fast, CAD-free validation ─────────────────────────────────────────

def test_defaults_are_clean():
    result = buildabatt.check(buildabatt.default_parameters())
    assert result.warnings == []
    assert "fingers" in result.layout


def test_unknown_key_warns_with_suggestion():
    result = buildabatt.check({"plate_xx": 250})
    (w,) = result.warnings
    assert w.code == "unknown_parameter"
    assert w.parameters["suggestion"] == "plate_x"
    assert "plate_xx" not in result.parameters.to_dict()


def test_webapp_ui_keys_are_not_flagged():
    assert buildabatt.check({"mirror_concentrate_settings": True}).warnings == []


@pytest.mark.parametrize("overrides, code", [
    ({"manifold_type": "serpentine", "serpentine_amplitude": 1.0}, "deprecated_manifold_pattern"),
    ({"manifold_type": "zigzag"}, "unknown_manifold_type"),
    ({"trunk_geometry": "zigzag"}, "unknown_trunk_geometry"),
    ({"cell_architecture": "batery"}, "unknown_cell_architecture"),
    ({"rib_thickness": 150}, "no_distribution_channels"),
    ({"cell_architecture": "fcdi_3", "middle_trunk_geometry": "serpentine"}, "parameter_not_applied"),
])
def test_fallback_warnings(overrides, code):
    assert code in codes(buildabatt.check(overrides).warnings)


def test_inherited_unapplied_setting_is_info_only():
    result = buildabatt.check({"cell_architecture": "fcdi_3", "trunk_geometry": "serpentine"})
    (w,) = [w for w in result.warnings if w.code == "parameter_not_applied"]
    assert w.severity == "info"


def test_duplicate_warnings_are_collapsed():
    # The channel layout is evaluated more than once per run; report once.
    result = buildabatt.check({"manifold_type": "serpentine", "serpentine_amplitude": 1.0})
    assert codes(result.warnings).count("deprecated_manifold_pattern") == 1


def test_failure_carries_warnings_collected_so_far():
    with pytest.raises(buildabatt.GeometryStepError) as exc:
        buildabatt.check({"grommet_outer_diameter": 5, "plate_xx": 1})
    assert exc.value.failed_step == "Parameter Validation"
    assert codes(exc.value.warnings) == ["unknown_parameter"]


def test_load_parameters_accepts_file_and_json_string(tmp_path):
    path = tmp_path / "cell.json"
    path.write_text(json.dumps({"plate_x": 123}))
    assert buildabatt.load_parameters(path).plate_x == 123
    assert buildabatt.load_parameters(str(path)).plate_x == 123
    assert buildabatt.load_parameters('{"plate_x": 7}').plate_x == 7


# ── diagnostics: the extension point for future warnings ──────────────────────

def test_emit_warning_outside_collector_falls_back_to_python_warnings():
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        emit_warning("custom_check", "something to look at", value=1)
    assert isinstance(caught[0].message, GeometryWarning)
    assert caught[0].message.warning.parameters == {"value": 1}


def test_nested_collectors_forward_to_parent():
    with collect_warnings() as outer:
        with collect_warnings() as inner:
            emit_warning("a", "first", category="physics", severity="info")
        assert len(inner) == 1
    assert outer.to_list()[0]["category"] == "physics"


# ── CLI ───────────────────────────────────────────────────────────────────────

def test_cli_check_strict_exit_codes(tmp_path, capsys):
    params = tmp_path / "p.json"
    assert cli_main(["defaults", "-o", str(params)]) == 0
    assert cli_main(["check", str(params), "--strict"]) == 0
    assert cli_main(["check", str(params), "--set", "plate_xx=1"]) == 0
    assert cli_main(["check", str(params), "--set", "plate_xx=1", "--strict"]) == 2
    assert cli_main(["check", str(params), "--set", "plate_x=abc"]) == 1


def test_cli_json_output_is_parseable(tmp_path, capsys):
    params = tmp_path / "p.json"
    params.write_text("{}")
    capsys.readouterr()
    cli_main(["check", str(params), "--json", "--set", "manifold_type=tiledd"])
    out = json.loads(capsys.readouterr().out)
    assert out["warnings"][0]["code"] == "unknown_manifold_type"


# ── generate(): full CAD export (slow, ~15 s) ─────────────────────────────────

def test_generate_exports_parts_and_report(tmp_path):
    out = tmp_path / "cell"
    result = buildabatt.generate(
        {"plate_x": 120, "plate_y": 120, "electrode_x": 70, "electrode_y": 70,
         "current_collector_tab_width": 20, "unknown_thing": 1},
        out, zip_path=tmp_path / "cell.zip",
    )
    names = {p.relative_to(out).as_posix() for p in result.files}
    for expected in ["gasket/gasket.dxf", "flow_frame/flow_frame.step", "end_plate/end_plate.dxf",
                     "flow_field_fluid_domain/flow_field_fluid_domain.step",
                     "build_parameters.json", "BOM.txt", "generation_report.json"]:
        assert expected in names
    assert all(p.exists() for p in result.files)

    report = json.loads((out / "generation_report.json").read_text())
    assert report["status"] == "success"
    assert [w["code"] for w in report["warnings"]] == ["unknown_parameter"]

    # The exported parameters reproduce the build exactly (and drop the unknown key).
    exported = json.loads((out / "build_parameters.json").read_text())
    assert "unknown_thing" not in exported and exported["plate_x"] == 120
    assert buildabatt.check(exported).warnings == []
    assert result.zip_path.exists()


def test_generate_failure_writes_failed_report(tmp_path):
    with pytest.raises(buildabatt.GeometryStepError):
        buildabatt.generate({"grommet_outer_diameter": 5}, tmp_path / "bad")
    report = json.loads((tmp_path / "bad" / "generation_report.json").read_text())
    assert report["status"] == "failed"
    assert report["error"]["failed_step"] == "Parameter Validation"


def test_layout_errors_are_structured():
    # Pattern validation errors surface as GeometryStepError, not a bare ValueError.
    with pytest.raises(buildabatt.GeometryStepError) as exc:
        buildabatt.check({"manifold_type": "serpentine", "serpentine_amplitude": 5.0})
    assert exc.value.failed_step == "Compute Wireframe Layout"
    assert "deprecated_manifold_pattern" in codes(exc.value.warnings)
