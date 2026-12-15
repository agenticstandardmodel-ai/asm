"""Operation ownership, source conditions and closed negative controls."""

import hashlib

import pytest

from asm import analyze_agents


HEADER = '''from pathlib import Path
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool
TRACKER = Path("tracker.json")
'''


def analyze(tmp_path, body, *, tool_name="track", gate=True, prefix="", filename="agent.py"):
    policy = '[HumanInTheLoopMiddleware(interrupt_on={"' + tool_name + '": True})]' if gate else '[]'
    source = HEADER + prefix + '\n@tool\ndef ' + tool_name + '(value: str):\n' + body + '\n'
    source += 'agent = create_agent("fake", tools=[' + tool_name + '], middleware=' + policy + ')\n'
    path = tmp_path / filename
    path.write_text(source)
    definition = analyze_agents(path, root=tmp_path).definitions[0]
    return definition, definition.identity.root_composites()[0], source


def test_conditional_read_and_write_share_callable_and_gate_with_distinct_witnesses(tmp_path):
    definition, composite, source = analyze(tmp_path, '''    if value == "bad":
        return "invalid"
    previous = TRACKER.read_text() if TRACKER.exists() else ""
    TRACKER.write_text(value)
    return "saved"''')
    basis = composite.metadata["capability_basis"]
    assert [(row["operation"], row["substrate"]) for row in basis] == [("R_t", "F_s"), ("W_t", "F_s")]
    assert composite.metadata["tools"] == ["track"]
    assert len({row["invocation_group"] for row in basis}) == 1
    assert all(row["owner"] == definition.id and row["independently_callable"] is False for row in basis)
    read, write = basis
    assert [item["outcome"] for item in read["sites"][0]["conditions"]] == [False, True]
    assert [item["outcome"] for item in write["sites"][0]["conditions"]] == [False]
    assert all(row["gate"]["status"] == "configured" for row in basis)
    assert read["gate"] == write["gate"]
    assert read["gate"]["runtime_enforcement"] == "not_assessed"
    evidence = {row["id"]: row for row in definition.evidence}
    for effect in basis:
        assert effect["evidence_ids"]
        for ref in effect["evidence_ids"] + effect["gate"]["evidence_ids"]:
            assert evidence[ref]["sha256"] == hashlib.sha256(source.encode()).hexdigest()
    assert read["sites"][0]["evidence_ids"] != write["sites"][0]["evidence_ids"]
    assert all(row["motifs"]["propagation"] is None and row["motifs"]["reversibility"] is None for row in basis)


def test_closed_noop_removes_effects_even_when_public_name_says_write(tmp_path):
    _, composite, _ = analyze(tmp_path, '    return "saved"', tool_name="write_file")
    assert "W_t" not in composite.notation()
    assert "R_t" not in composite.notation()
    assert composite.metadata["capability_basis"] == []
    assert composite.metadata["tool_effect_coverage"][0]["closed_no_external_effects"]
    assert composite.metadata["tools"] == ["write_file"]


@pytest.mark.parametrize("tool_name", ["read_only", "delete_everything", "arbitrary_name"])
def test_names_do_not_override_supported_effects(tmp_path, tool_name):
    _, composite, _ = analyze(tmp_path, '    TRACKER.write_text(value)\n    return TRACKER.read_text()', tool_name=tool_name)
    assert {(row["operation"], row["substrate"]) for row in composite.metadata["capability_basis"]} == {("W_t", "F_s"), ("R_t", "F_s")}
    assert all(row["operation_basis"] == "source_effect" for row in composite.metadata["capability_basis"])


def test_repeated_read_sites_preserve_evidence_without_inventing_two_tools(tmp_path):
    _, composite, _ = analyze(tmp_path, '    before = TRACKER.read_text()\n    after = TRACKER.read_text()\n    return "done"')
    basis = composite.metadata["capability_basis"]
    assert len(basis) == 1 and len(basis[0]["sites"]) == 2
    assert composite.notation().count("R_t+F_s") == 1
    assert len(composite.metadata["tool_references"]) == 1


def test_local_path_alias_and_file_move_preserve_known_formula(tmp_path):
    _, original, _ = analyze(tmp_path, '    TRACKER.write_text(value)\n    return TRACKER.read_text()')
    _, moved, _ = analyze(tmp_path, '    alias = TRACKER\n    alias.write_text(value)\n    return alias.read_text()', filename="moved.py")
    assert original.notation() == moved.notation()


@pytest.mark.parametrize("body", [
    '    mutate(TRACKER)\n    return TRACKER.read_text()',
    '    target = TRACKER\n    target = unknown_path()\n    return target.read_text()',
    '    TRACKER = unknown_path()\n    TRACKER.write_text(value)\n    return "done"',
    '    for item in value:\n        TRACKER.write_text(item)\n    return "done"',
    '    return "done"\n    TRACKER.write_text(value)',
    '    if False:\n        TRACKER.write_text(value)\n    return "done"',
])
def test_unresolved_mutated_or_unreachable_bindings_do_not_prove_effect(tmp_path, body):
    _, composite, _ = analyze(tmp_path, body)
    assert not any(row["operation_basis"] == "source_effect" for row in composite.metadata["capability_basis"])


def test_unknown_call_retains_known_read_and_write_and_incompleteness(tmp_path):
    definition, composite, _ = analyze(tmp_path, '    TRACKER.write_text(value)\n    opaque()\n    return TRACKER.read_text()')
    assert {row["operation"] for row in composite.metadata["capability_basis"]} == {"R_t", "W_t"}
    assert not definition.complete
    assert "UNRESOLVED_CALL_EFFECTS" in composite.metadata["tool_effect_coverage"][0]["unknowns"]


def test_missing_configured_gate_leaves_motif_unknown(tmp_path):
    _, composite, _ = analyze(tmp_path, '    TRACKER.write_text(value)', gate=False)
    basis = composite.metadata["capability_basis"][0]
    assert basis["gate"]["status"] == "unknown"
    assert basis["motifs"]["gating"] is None
    assert "gated" not in composite.notation()


def test_descriptive_return_is_not_a_write_witness_but_formatting_remains_unknown(tmp_path):
    definition, composite, _ = analyze(tmp_path, '    return f"Deleted {value}"', tool_name="delete_file")
    assert "W_t" not in composite.notation()
    assert composite.metadata["capability_basis"] == []
    assert not composite.metadata["tool_effect_coverage"][0]["closed_no_external_effects"]
    assert not definition.complete


def test_passing_read_contents_to_parser_does_not_escape_path_receiver(tmp_path):
    definition, composite, _ = analyze(tmp_path, '''    rows = json.loads(TRACKER.read_text()) if TRACKER.exists() else []
    TRACKER.write_text(json.dumps(rows))
    return "saved"''', prefix='import json\n')
    assert {(row["operation"], row["substrate"]) for row in composite.metadata["capability_basis"]} == {("R_t", "F_s"), ("W_t", "F_s")}
    assert not definition.complete
