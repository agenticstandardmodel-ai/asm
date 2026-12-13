"""The snapshot drawing must use the existing ASM notation and show coverage."""

import json

import pytest

from asm.cli import main


@pytest.mark.parametrize("fmt,marker", [("mermaid", "flowchart"), ("dot", "digraph")])
def test_snapshot_drawing_preserves_element_notation_and_reports_partial_scope(tmp_path, capsys, fmt, marker):
    (tmp_path / "agent.py").write_text(
        'from deepagents import create_deep_agent\n'
        'agent = create_deep_agent(model="fake", tools=[], '
        'subagents=[{"name": "child", "model": "fake", "tools": []}])\n'
    )
    config = tmp_path / "asm.json"
    config.write_text(json.dumps({"schema_version": "1", "application": {
        "id": "test", "profile": "test", "entrypoints": {"main": "agent.py:agent"}}}))
    result = main(["snapshot", "--root", str(tmp_path), "--config", str(config),
                   "--format", fmt, "--fail-on-incomplete"])
    captured = capsys.readouterr()
    assert result == 3
    assert marker in captured.out
    assert "G_c" in captured.out
    assert "W_m" in captured.out
    assert "A2" in captured.out or "A_2" in captured.out
    assert "I_ext" in captured.out
    assert "INCOMPLETE ANALYSIS" in captured.err
    assert "DEEPAGENTS_IMPLICIT_HARNESS_NOT_EXPANDED" in captured.err
    assert "INCOMPLETE ANALYSIS" not in captured.out
