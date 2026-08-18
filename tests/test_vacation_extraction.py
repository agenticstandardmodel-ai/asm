"""Extract structural identity from the paper's own worked example
(Section 6 / Supplementary Material) and assert it matches the formulas
derived by hand in the paper's Figure 12, exactly."""

import os

import pytest

from asm.extraction import extract, extract_declared
from asm import requirements as req

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "vacation_agent.py")

MAIN_EFFECTIVE = "E_s-(G_c·W_m·W_s·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(W_t+D_b)·(C_t+E_x))"
SUBAGENT_EFFECTIVE = "E_s-(G_c·W_m·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(R_t+E_x)·(W_t+E_x)[gated])"


@pytest.fixture(scope="module")
def effective():
    return extract(FIXTURE)


@pytest.fixture(scope="module")
def declared():
    return extract_declared(FIXTURE)


def test_composite_names(effective):
    assert set(effective.composites) == {"main-agent", "flights-agent", "hotel-agent"}


def test_main_agent_formula_matches_paper(effective):
    assert effective["main-agent"].notation() == MAIN_EFFECTIVE


def test_subagent_formulas_match_paper(effective):
    assert effective["flights-agent"].notation() == SUBAGENT_EFFECTIVE
    assert effective["hotel-agent"].notation() == SUBAGENT_EFFECTIVE


def test_delegation_edges(effective):
    edges = {(d.source, d.target) for d in effective.delegations}
    assert edges == {("main-agent", "flights-agent"), ("main-agent", "hotel-agent")}


def test_main_agent_has_input_boundary(effective):
    assert len(effective["main-agent"].input_boundaries) == 1
    assert effective["main-agent"].input_boundaries[0].notation() == "I_ext→E_s"


def test_subagents_have_no_direct_input_boundary(effective):
    assert effective["flights-agent"].input_boundaries == []
    assert effective["hotel-agent"].input_boundaries == []


def test_gates_resolved_from_interrupt_on(effective):
    from asm.graph import StructuralGraph

    sg = StructuralGraph.from_identity(effective)
    gated = {sg.g.nodes[n]["symbol"] for n in sg.gated_nodes()}
    assert gated == {"W_t"}
    # both booking write-couplings are gated; the two search reads are not
    gated_nodes = sg.gated_nodes()
    assert len(gated_nodes) == 2  # book_flight and book_hotel


def test_sandbox_containment_detected(effective):
    from asm.graph import StructuralGraph

    sg = StructuralGraph.from_identity(effective)
    contained = sg.contained_nodes("sandbox")
    # each of the 3 composites contributes 3 contained nodes (Rt+Fs, Wt+Fs, Lt+Ce)
    assert len(contained) == 9


def test_declared_identity_omits_harness_capabilities(declared):
    # Section 6.4: "A derivation restricted to that list would therefore
    # produce a structural identity that omits capabilities present in
    # the deployed construction."
    main = declared["main-agent"]
    symbols = {e.symbol for e in main.formula.elements()}
    assert "W_s" not in symbols
    assert "F_s" not in symbols
    assert "C_e" not in symbols
    # the response channel is harness-supplied too (Section 6.1)
    assert not any(sym == "C_t" for sym in symbols)


def test_declared_identity_omits_gate(declared):
    # interrupt_on is middleware config, not part of the tool declaration
    formula = declared["flights-agent"].notation()
    assert "[gated]" not in formula


def test_no_delegation_in_declared_identity(declared):
    assert declared.delegations == []


def test_drift_report_flags_every_composite(declared, effective):
    reports = req.diff(declared, effective)
    assert all(r.drifted for r in reports)
    main_report = next(r for r in reports if r.composite == "main-agent")
    assert set(main_report.added_elements) >= {"W_s", "F_s", "C_e", "C_t"}


def test_tool_operation_classification_matches_table4(effective):
    # Table 4 in the paper: search_* -> R_t+E_x, book_* -> W_t+E_x (gated),
    # save_itinerary -> W_t+D_b.
    main_formula = effective["main-agent"].notation()
    assert "(W_t+D_b)" in main_formula
    sub_formula = effective["flights-agent"].notation()
    assert "(R_t+E_x)" in sub_formula
    assert "(W_t+E_x)[gated]" in sub_formula
