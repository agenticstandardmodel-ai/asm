"""Refactoring invariance is separate from source provenance and completeness."""

from copy import deepcopy

import pytest

from asm import (
    Bond, Composite, Containment, Coupling, Formula, Gated, InputBoundary, Leaf,
    Motifs, StructuralIdentity, analyze_agents, compare_agent_structures,
)
from asm.coverage import Diagnostic, UNRESOLVED


def effect(operation, *, gating="ungated"):
    return Motifs(Coupling(operation, "F_s"), propagation="terminal", gating=gating,
                  reversibility="irreversible" if operation == "W_t" else None)


def modeled(name, tools, *, reverse_core=False):
    core = [Leaf("G_c"), Leaf("W_m")]
    if reverse_core:
        core.reverse()
    rows, coverage, exposed = [], [], []
    for tool, operations in tools:
        tool_id = f"{name}:{tool}"
        exposed.append(tool)
        coverage.append({"tool": tool, "tool_id": tool_id, "owner": name,
                         "complete": True, "unknowns": [],
                         "closed_no_external_effects": not operations})
        for node in operations:
            core.append(node)
            coupling = node.child
            motifs = node.to_dict()
            rows.append({"tool": tool, "tool_id": tool_id, "owner": name,
                         "invocation_group": tool_id, "operation": coupling.operation,
                         "substrate": coupling.substrate, "motifs": motifs,
                         "operation_basis": "explicit_model", "substrate_basis": "explicit_model",
                         "conditional": False, "evidence_ids": [f"evidence:{name}:{tool}"]})
    return StructuralIdentity(source=f"{name}.py:100").add(Composite(
        name, Formula(Bond(Leaf("E_s"), tuple(core))), [InputBoundary()],
        {"tools": exposed, "capability_basis": rows, "tool_effect_coverage": coverage},
    ))


def test_agent_tool_and_file_renames_and_independent_reordering_preserve_structure():
    left = modeled("entry.py:build", [("track", [effect("R_t"), effect("W_t")]),
                                      ("lookup", [effect("R_t")])])
    right = modeled("moved.py:factory", [("query", [effect("R_t")]),
                                         ("persist", [effect("W_t"), effect("R_t")])], reverse_core=True)
    result = compare_agent_structures(left, right)
    assert result.status == "equivalent" and result.known_structure_equal
    assert result.unknowns == ()
    assert not result.to_dict()["provenance_compared"]
    assert left.to_dict() != right.to_dict()


def test_one_tool_with_two_effects_differs_from_two_independent_tools():
    joined = modeled("joined", [("track", [effect("R_t"), effect("W_t")])])
    separate = modeled("separate", [("read", [effect("R_t")]), ("write", [effect("W_t")])])
    assert joined["joined"].notation() == separate["separate"].notation()
    result = compare_agent_structures(joined, separate)
    assert result.status == "different" and not result.known_structure_equal
    assert "supported_difference" in result.reasons


def test_agent_names_cannot_change_the_meaning_of_element_boundary_targets():
    before = modeled("E_s", [("read", [effect("R_t")])])
    after = modeled("renamed", [("fetch", [effect("R_t")])])
    assert compare_agent_structures(before, after).status == "equivalent"


@pytest.mark.parametrize("after", [
    [("track", [effect("R_t")])],
    [("track", [effect("R_t"), effect("W_t", gating="gated")])],
    [("track", [effect("R_t"), effect("R_t"), effect("W_t")])],
])
def test_effect_removal_gate_change_and_coupling_multiplicity_are_structural(after):
    before = modeled("before", [("track", [effect("R_t"), effect("W_t")])])
    result = compare_agent_structures(before, modeled("after", after))
    assert result.status == "different" and not result.known_structure_equal


def test_a_resolved_noop_tool_retains_its_callable_boundary():
    no_tools = modeled("none", [])
    noop = modeled("noop", [("placeholder", [])])
    assert no_tools["none"].notation() == noop["noop"].notation()
    result = compare_agent_structures(no_tools, noop)
    assert result.status == "different" and not result.known_structure_equal


def test_legacy_gate_and_explicit_motifs_have_the_same_structural_meaning():
    old = StructuralIdentity().add(Composite("old", Formula(Bond(Leaf("E_s"), (
        Gated(Motifs(Coupling("W_t", "F_s"), propagation="terminal", reversibility="irreversible")),
    )))))
    explicit = StructuralIdentity().add(Composite("new", Formula(Bond(Leaf("E_s"), (
        effect("W_t", gating="gated"),
    )))))
    assert compare_agent_structures(old, explicit).status == "equivalent"


def test_shared_containment_membership_survives_scope_renaming_and_grouping():
    before = StructuralIdentity().add(Composite("before", Formula(Bond(Leaf("E_s"), (
        Containment((effect("R_t"), effect("W_t")), scope="scratch"),
    )))))
    after = StructuralIdentity().add(Composite("after", Formula(Bond(Leaf("E_s"), (
        Containment((effect("W_t"),), scope="renamed"),
        Containment((effect("R_t"),), scope="renamed"),
    )))))
    split = StructuralIdentity().add(Composite("split", Formula(Bond(Leaf("E_s"), (
        Containment((effect("W_t"),), scope="one"),
        Containment((effect("R_t"),), scope="two"),
    )))))
    assert compare_agent_structures(before, after).status == "equivalent"
    assert compare_agent_structures(before, split).status == "different"


def core_agents(names):
    si = StructuralIdentity()
    for name in names:
        si.add(Composite(name, Formula(Bond(Leaf("E_s"), (Leaf("G_c"), Leaf("W_m"))))))
    return si


def test_delegation_topology_and_agent_ownership_survive_renaming():
    left = core_agents(["lead", "child", "leaf"]).delegate("lead", "child").delegate("child", "leaf")
    renamed = core_agents(["z", "x", "y"]).delegate("x", "z").delegate("z", "y")
    star = core_agents(["x", "y", "z"]).delegate("x", "y").delegate("x", "z")
    assert compare_agent_structures(left, renamed).status == "equivalent"
    assert compare_agent_structures(left, star).status == "different"


def test_exact_isomorphism_does_not_equate_regular_graphs_with_the_same_counts():
    cycle = core_agents([str(i) for i in range(6)])
    triangles = core_agents([str(i) for i in range(6)])
    for i in range(6):
        cycle.delegate(str(i), str((i + 1) % 6))
        triangles.delegate(str(i), str((i // 3) * 3 + (i + 1) % 3))
    result = compare_agent_structures(cycle, triangles)
    assert result.status == "different" and not result.known_structure_equal


def test_incomplete_inventory_cannot_establish_equivalence_or_absence():
    left = modeled("before", [("read", [effect("R_t")])])
    right = deepcopy(left)
    left.note(Diagnostic(UNRESOLVED, "before", "tools", "dynamic", "UNRESOLVED_TOOL_INVENTORY"))
    equal = compare_agent_structures(left, right)
    assert equal.status == "unknown" and equal.known_structure_equal
    richer = modeled("after", [("track", [effect("R_t"), effect("W_t")])])
    changed = compare_agent_structures(left, richer)
    assert changed.status == "unknown" and not changed.known_structure_equal
    assert "supported_difference" in changed.reasons


def test_omitted_motifs_prevent_a_complete_equivalence_claim():
    left = StructuralIdentity().add(Composite("a", Formula(Bond(Leaf("E_s"), (Coupling("W_t", "F_s"),)))))
    right = deepcopy(left)
    result = compare_agent_structures(left, right)
    assert result.status == "unknown" and result.known_structure_equal
    assert any("unexamined_motif:reversibility" in reason for reason in result.unknowns)


def test_unknown_profiles_and_heuristic_capabilities_remain_visible():
    left = modeled("a", [("read", [effect("R_t")])])
    left["a"].metadata["configuration"] = {"status": "supplied", "parameters": {"mode": "read"},
                                         "framework_profiles": "not_expanded"}
    left["a"].metadata["capability_basis"][0]["needs_review"] = True
    result = compare_agent_structures(left, deepcopy(left))
    assert result.status == "unknown" and result.known_structure_equal
    assert any("not_expanded" in reason for reason in result.unknowns)
    assert any("heuristic_capability" in reason for reason in result.unknowns)


def test_unmapped_effect_ownership_cannot_be_guessed_from_formula_order():
    si = modeled("a", [("first", [effect("R_t")]), ("second", [effect("R_t")])])
    si["a"].formula = Formula(Bond(Leaf("E_s"), (
        effect("R_t"), Bond(Leaf("G_c"), (effect("R_t"),)),
    )))
    result = compare_agent_structures(si, deepcopy(si))
    assert result.status == "unknown" and result.known_structure_equal
    assert any("ambiguous_tool_effect_ownership" in reason for reason in result.unknowns)


def test_condition_syntax_is_preserved_but_variable_renaming_is_not_guessed():
    left = modeled("a", [("write", [effect("W_t")])])
    row = left["a"].metadata["capability_basis"][0]
    row["conditional"] = True
    row["sites"] = [{"conditional": True, "conditions": [
        {"expression": "enabled", "outcome": True, "evidence_ids": ["file1:1"]},
    ]}]
    same = deepcopy(left)
    same["a"].metadata["capability_basis"][0]["sites"][0]["conditions"][0]["evidence_ids"] = ["elsewhere:200"]
    comparison = compare_agent_structures(left, same)
    assert comparison.status == "unknown" and comparison.known_structure_equal
    renamed = deepcopy(same)
    renamed["a"].metadata["capability_basis"][0]["sites"][0]["conditions"][0]["expression"] = "flag"
    changed = compare_agent_structures(left, renamed)
    assert changed.status == "unknown" and not changed.known_structure_equal
    assert any("condition_semantics_not_resolved" in reason for reason in changed.unknowns)


def test_source_moves_aliases_and_declaration_order_preserve_known_projection(tmp_path):
    before = tmp_path / "before"
    after = tmp_path / "after"
    before.mkdir()
    after.mkdir()
    (before / "agent.py").write_text('''from pathlib import Path
from langchain.agents import create_agent
def read():
    return Path("notes.txt").read_text()
def write():
    Path("notes.txt").write_text("ok")
agent = create_agent(model="test:model", tools=[read, write])
''')
    (after / "operations.py").write_text('''from pathlib import Path as File
def save():
    File("notes.txt").write_text("ok")
def load():
    return File("notes.txt").read_text()
''')
    (after / "moved.py").write_text('''from langchain.agents import create_agent as make
from operations import load as fetch, save as persist
renamed = make(model="test:model", tools=[persist, fetch])
''')
    a = analyze_agents(before / "agent.py", root=before).definitions[0]
    b = analyze_agents(after / "moved.py", root=after).definitions[0]
    result = compare_agent_structures(a, b)
    assert result.known_structure_equal
    assert result.status == "unknown"  # profiles and applicable motifs remain open
    assert a.id != b.id and a.evidence != b.evidence


def test_empty_inventory_and_wrong_input_are_not_equivalence_proofs():
    result = compare_agent_structures(StructuralIdentity(), StructuralIdentity())
    assert result.status == "unknown" and result.known_structure_equal
    with pytest.raises(TypeError, match="AgentDefinition or StructuralIdentity"):
        compare_agent_structures({}, StructuralIdentity())
