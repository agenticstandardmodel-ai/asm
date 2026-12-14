"""Structural motif assertions must survive every formula projection.

These are explicit model-construction tests, not evidence that source analysis
or runtime observation inferred the annotations supplied by the test author.
"""

import pytest

from asm import Bond, Composite, Containment, Coupling, Formula, Gated, Leaf, Motifs
from asm.graph import StructuralGraph
from asm.identity import StructuralIdentity
from asm.requirements import Contained, Gate, NoCoupling, diff, evaluate_all


def identity(*children):
    return StructuralIdentity().add(Composite("agent", Formula(Bond(Leaf("E_s"), children))))


def test_explicit_motif_notation_and_legacy_gate_are_compatible():
    write = Coupling("W_t", "F_s")
    annotated = Motifs(write, propagation="propagating", gating="gated", reversibility="reversible")
    assert annotated.as_item() == "(W_t+F_s)[propagating, gated, reversible]"
    assert Gated(write).notation() == Motifs(write, gating="gated").notation() == "W_t+F_s[gated]"
    assert Gated(Motifs(write, propagation="terminal", reversibility="irreversible")).as_item() == (
        "(W_t+F_s)[terminal, gated, irreversible]"
    )
    assert [el.symbol for el in annotated.elements()] == ["W_t", "F_s"]


def test_omitted_motifs_remain_unexamined():
    write = Coupling("W_t", "F_s")
    omitted = Motifs(write)
    assert omitted.notation() == write.notation()
    assert omitted.to_dict() == {"propagation": None, "gating": None, "reversibility": None}
    graph = StructuralGraph.from_identity(identity(write))
    data = graph.g.nodes[graph.nodes_by_kind("coupling")[0]]
    assert data["motifs"] == omitted.to_dict()
    assert "terminal" not in graph.to_dot()
    assert "ungated" not in graph.to_mermaid()
    assert "irreversible" not in graph.to_dot()


@pytest.mark.parametrize("operation", ["R_t", "L_t", "C_t"])
def test_reversibility_has_no_nonwrite_value(operation):
    with pytest.raises(ValueError, match="only for W_t"):
        Motifs(Coupling(operation, "E_x"), reversibility="reversible")
    assert Motifs(Coupling(operation, "E_x"), propagation="terminal", gating="ungated").as_item() == (
        f"({operation}+E_x)[terminal, ungated]"
    )


@pytest.mark.parametrize("values", [
    {"propagation": "unknown"}, {"gating": False}, {"reversibility": "compensated"},
])
def test_unsupported_or_ambiguous_annotations_are_rejected(values):
    with pytest.raises(ValueError):
        Motifs(Coupling("W_t", "F_s"), **values)


def test_annotations_belong_to_one_coupling_and_cannot_contradict_a_gate():
    with pytest.raises(TypeError, match="one Coupling"):
        Motifs(Leaf("W_t"), gating="gated")
    with pytest.raises(ValueError, match="both gated and ungated"):
        Gated(Motifs(Coupling("W_t", "F_s"), gating="ungated"))


def test_drawings_and_json_keep_each_couplings_motifs_and_containment():
    read = Motifs(Coupling("R_t", "F_s"), propagation="terminal", gating="ungated")
    write = Motifs(Coupling("W_t", "F_s"), propagation="propagating", gating="gated", reversibility="reversible")
    si = identity(Leaf("G_c"), Containment((read, write), scope="workspace"))
    graph = StructuralGraph.from_identity(si)
    couplings = {d["symbol"]: d for _, d in graph.g.nodes(data=True) if d.get("kind") == "coupling"}
    assert couplings["R_t"]["motifs"] == read.to_dict()
    assert couplings["W_t"]["motifs"] == write.to_dict()
    assert couplings["R_t"]["contained_in"] == couplings["W_t"]["contained_in"] == "workspace"
    assert len(graph.gated_nodes()) == 1
    assert len([d for d in graph.to_json_dict()["nodes"] if d.get("motifs") == write.to_dict()]) == 1
    for rendering in (si["agent"].notation(), graph.to_dot(), graph.to_mermaid()):
        assert "[terminal, ungated]" in rendering
        assert "[propagating, gated, reversible]" in rendering
    assert not NoCoupling("W_t").evaluate(si["agent"]).satisfied
    assert Contained("W_t", scope="workspace").evaluate(si["agent"]).satisfied
    assert Gate("W_t").evaluate(si["agent"]).satisfied


def test_gate_requirement_distinguishes_unexamined_from_explicit_ungated():
    unexamined = evaluate_all(identity(Coupling("W_t", "F_s")), [Gate("W_t")])[0]
    assert not unexamined.satisfied and unexamined.incomplete
    assert "unexamined" in unexamined.detail and "ungated" not in unexamined.detail
    ungated = evaluate_all(identity(Motifs(Coupling("W_t", "F_s"), gating="ungated")), [Gate("W_t")])[0]
    assert not ungated.satisfied and not ungated.incomplete
    assert ungated.detail == "ungated: W_t+F_s"
    gated = evaluate_all(identity(Motifs(Coupling("W_t", "F_s"), gating="gated")), [Gate("W_t")])[0]
    assert gated.satisfied and not gated.incomplete


def test_gate_around_a_scope_is_preserved_for_each_member_in_the_drawing():
    si = identity(Gated(Containment((Coupling("R_t", "F_s"), Coupling("W_t", "F_s")))))
    graph = StructuralGraph.from_identity(si)
    assert len(graph.gated_nodes()) == 2
    for node in graph.nodes_by_kind("coupling"):
        assert graph.g.nodes[node]["motifs"]["gating"] == "gated"
    assert Gate("R_t").evaluate(si["agent"]).satisfied
    assert Gate("W_t").evaluate(si["agent"]).satisfied


def test_motif_change_is_structural_drift_without_a_new_element():
    before = identity(Motifs(Coupling("W_t", "D_b"), propagation="terminal", reversibility="reversible"))
    after = identity(Motifs(Coupling("W_t", "D_b"), propagation="propagating", reversibility="irreversible"))
    report = diff(before, after)[0]
    assert report.drifted
    assert report.added_elements == report.removed_elements == []
