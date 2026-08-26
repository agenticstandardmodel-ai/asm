"""Coverage for asm.cli — the primary documented interface (README leads
with it) had no dedicated tests before this file. Exercises every format,
both subcommands, the --fail-on-drift exit-code contract, the NEEDS REVIEW
stderr path, and the error path for a source no adapter recognizes."""

import json
import os

import pytest

from asm.cli import main

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
VACATION = os.path.join(FIXTURES, "vacation_agent.py")  # DeepAgents: drifts
GENERIC = os.path.join(FIXTURES, "react_search_agent.py")  # no harness: no drift
MUTATING = os.path.join(FIXTURES, "mutating_tools_agent.py")  # has review rows


# --- asm extract ---

def test_extract_text_matches_summary(capsys):
    assert main(["extract", VACATION]) == 0
    out = capsys.readouterr().out
    assert out.startswith("StructuralIdentity (effective)")
    assert "main-agent: E_s-(G_c·W_m·W_s·" in out
    assert "main-agent─A_2→flights-agent" in out


def test_extract_declared_flag_derives_declared_only(capsys):
    assert main(["extract", VACATION, "--declared"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("StructuralIdentity (declared)")
    # declared identity omits the harness-supplied sandbox/gate the
    # effective identity carries
    assert "sandbox" not in out
    assert "[gated]" not in out


def test_extract_format_json_is_well_formed(capsys):
    assert main(["extract", VACATION, "--format", "json"]) == 0
    out = capsys.readouterr().out
    payload = json.loads(out)
    assert payload["kind"] == "effective"
    assert set(payload["composites"]) == {"main-agent", "flights-agent", "hotel-agent"}
    assert payload["composites"]["flights-agent"]["formula"].startswith("E_s-(")


@pytest.mark.parametrize("fmt,marker", [("mermaid", "graph"), ("dot", "digraph")])
def test_extract_graph_formats_smoke(capsys, fmt, marker):
    assert main(["extract", VACATION, "--format", fmt]) == 0
    out = capsys.readouterr().out
    assert marker in out
    assert out.strip()  # non-empty


def test_extract_unrecognized_source_errors_cleanly(capsys, tmp_path):
    unrelated = tmp_path / "not_an_agent.py"
    unrelated.write_text("x = 1\n")
    assert main(["extract", str(unrelated)]) == 1
    err = capsys.readouterr().err
    assert "error:" in err
    assert "no registered adapter" in err


def test_extract_reports_needs_review_on_stderr(capsys):
    assert main(["extract", MUTATING]) == 0
    captured = capsys.readouterr()
    assert "(W_t+" in captured.out  # fail-safe operation landed in the formula
    assert "NEEDS REVIEW" in captured.err
    assert "update_search_index" in captured.err
    assert "confidence: low" in captured.err
    assert "frobnicate_widget" in captured.err
    assert "confidence: none" in captured.err


def test_extract_clean_fixture_has_no_review_noise(capsys):
    assert main(["extract", VACATION]) == 0
    assert "NEEDS REVIEW" not in capsys.readouterr().err


# --- asm diff ---

def test_diff_reports_drift_and_exits_zero_without_fail_on_drift(capsys):
    assert main(["diff", VACATION]) == 0
    out = capsys.readouterr().out
    assert "DRIFT DETECTED" in out
    assert "+ added:" in out


def test_diff_fail_on_drift_exits_two_when_drifted(capsys):
    assert main(["diff", VACATION, "--fail-on-drift"]) == 2


def test_diff_fail_on_drift_exits_zero_when_no_drift(capsys):
    assert main(["diff", GENERIC, "--fail-on-drift"]) == 0
    out = capsys.readouterr().out
    assert "DRIFT DETECTED" not in out


def test_diff_unrecognized_source_errors_cleanly(capsys, tmp_path):
    unrelated = tmp_path / "not_an_agent.py"
    unrelated.write_text("x = 1\n")
    assert main(["diff", str(unrelated)]) == 1
    assert "error:" in capsys.readouterr().err


# --- argument parsing ---

def test_no_command_is_a_usage_error():
    with pytest.raises(SystemExit) as exc_info:
        main([])
    assert exc_info.value.code == 2  # argparse's own exit code for missing subcommand
