import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent


def _load_tool():
    spec = importlib.util.spec_from_file_location(
        "coverage_gate", ROOT / "tools" / "coverage_gate.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _report(tmp_path, *, lines, branches):
    """A `coverage.json` with 1000 statements and 1000 branches at the given percentages."""
    totals = {
        "num_statements": 1000,
        "covered_lines": lines * 10,
        "num_branches": 1000,
        "covered_branches": branches * 10,
    }
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps({"totals": totals}))
    return path


def _run(tmp_path, *, lines, branches):
    tool = _load_tool()
    report = _report(tmp_path, lines=lines, branches=branches)
    return tool.main(["--report", str(report), "--lines", "90", "--branches", "80"])


def test_gate_fails_under_line_limit(tmp_path, capsys):
    assert _run(tmp_path, lines=89, branches=95) == 1
    assert "lines" in capsys.readouterr().out


def test_gate_fails_under_branch_limit(tmp_path, capsys):
    assert _run(tmp_path, lines=95, branches=79) == 1
    assert "branches" in capsys.readouterr().out


def test_gate_passes_at_limits(tmp_path):
    assert _run(tmp_path, lines=90, branches=80) == 0


def test_gate_fails_for_a_report_without_branch_data(tmp_path, capsys):
    tool = _load_tool()
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps({"totals": {"num_statements": 10, "covered_lines": 10}}))
    assert tool.main(["--report", str(path), "--lines", "90", "--branches", "80"]) == 1
    assert "branch" in capsys.readouterr().out
