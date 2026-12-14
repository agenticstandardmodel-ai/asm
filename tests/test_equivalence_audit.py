"""Independent topology and ownership controls for the canonical comparison."""

from copy import deepcopy

from asm import (
    Bond, Composite, Coupling, Formula, InputBoundary, Leaf, Motifs,
    StructuralIdentity, compare_agent_structures,
)


def operation(symbol, gated=False):
    return Motifs(Coupling(symbol, "F_s"), propagation="terminal",
                  gating="gated" if gated else "ungated",
                  reversibility="irreversible" if symbol == "W_t" else None)


def agent(name, assignments):
    nodes = [Leaf("G_c"), Leaf("W_m")]
    effects, coverage = [], []
    for tool, operations in assignments:
        ident = name + ":" + tool
        coverage.append({"owner": name, "tool": tool, "tool_id": ident, "complete": True})
        for node in operations:
            nodes.append(node)
            effects.append({"owner": name, "tool": tool, "tool_id": ident, "invocation_group": ident,
                            "operation": node.child.operation, "substrate": "F_s",
                            "motifs": node.to_dict(), "conditional": False,
                            "operation_basis": "explicit_model", "substrate_basis": "explicit_model"})
    return StructuralIdentity().add(Composite(name, Formula(Bond(Leaf("E_s"), tuple(nodes))),
        [InputBoundary()], {"tools": [tool for tool, _ in assignments],
                            "capability_basis": effects, "tool_effect_coverage": coverage}))


def test_ambiguous_positions_do_not_gain_a_difference_from_metadata_order():
    original = agent("one", [("pair", [operation("R_t"), operation("W_t")]),
                              ("single", [operation("R_t")])])
    original["one"].formula = Formula(Bond(Leaf("E_s"), (
        operation("R_t"), Bond(Leaf("G_c"), (operation("R_t"),)), operation("W_t"),
    )))
    reordered = deepcopy(original)
    reordered["one"].metadata["capability_basis"].reverse()
    reordered["one"].metadata["tool_effect_coverage"].reverse()
    result = compare_agent_structures(original, reordered)
    assert result.status == "unknown"
    assert result.known_structure_equal
    assert "supported_difference" not in result.reasons
    assert any("ambiguous_tool_effect_ownership" in value for value in result.unknowns)


def test_unqualified_heuristic_gate_does_not_greedily_consume_an_exact_gated_effect():
    original = agent("one", [("opaque", [operation("R_t")]),
                              ("exact", [operation("R_t", True), operation("W_t", True)])])
    original["one"].formula = Formula(Bond(Leaf("E_s"), (
        Leaf("G_c"), Coupling("R_t", "F_s"), operation("R_t", True), operation("W_t", True),
    )))
    row = original["one"].metadata["capability_basis"][0]
    row.pop("motifs")
    row["operation_basis"] = row["substrate_basis"] = "heuristic"
    row["needs_review"] = True
    reordered = deepcopy(original)
    reordered["one"].formula = Formula(Bond(Leaf("E_s"), tuple(reversed(original["one"].formula.root.children))))
    result = compare_agent_structures(original, reordered)
    assert result.status == "unknown"
    assert result.known_structure_equal
    assert "supported_difference" not in result.reasons


def team(root_operation, child_operation):
    result = agent("lead", [("action", [operation(root_operation)])])
    child = agent("child", [("action", [operation(child_operation)])])["child"]
    child.input_boundaries = []
    return result.add(child).delegate("lead", "child")


def test_effect_owner_swap_across_anchored_agent_boundaries_is_detected():
    result = compare_agent_structures(team("R_t", "W_t"), team("W_t", "R_t"))
    assert result.status == "different"
    assert not result.known_structure_equal


def test_delegation_direction_is_preserved_with_identical_element_counts():
    original = team("R_t", "W_t")
    changed = deepcopy(original)
    changed.delegations = []
    changed.delegate("child", "lead")
    result = compare_agent_structures(original, changed)
    assert result.status == "different"
    assert not result.known_structure_equal


def test_same_effect_and_tool_counts_do_not_hide_different_callable_groups():
    original = agent("one", [("pair", [operation("R_t"), operation("W_t")]),
                              ("single", [operation("R_t")])])
    changed = agent("two", [("pair", [operation("R_t"), operation("R_t")]),
                             ("single", [operation("W_t")])])
    result = compare_agent_structures(original, changed)
    assert result.status == "different"
    assert not result.known_structure_equal


def test_same_gate_count_does_not_hide_which_operation_is_gated():
    original = agent("one", [("both", [operation("R_t", True), operation("W_t")])])
    changed = agent("two", [("both", [operation("R_t"), operation("W_t", True)])])
    result = compare_agent_structures(original, changed)
    assert result.status == "different"
    assert not result.known_structure_equal


def test_independent_formula_tool_and_effect_reordering_preserves_closed_projection():
    original = agent("one", [("pair", [operation("R_t"), operation("W_t")]),
                              ("single", [operation("R_t")])])
    reordered = deepcopy(original)
    reordered["one"].formula = Formula(Bond(Leaf("E_s"), tuple(reversed(original["one"].formula.root.children))))
    for field in ("tools", "capability_basis", "tool_effect_coverage"):
        reordered["one"].metadata[field].reverse()
    result = compare_agent_structures(original, reordered)
    assert result.status == "equivalent"
    assert result.known_structure_equal
