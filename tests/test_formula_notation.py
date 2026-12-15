"""Check the supported core projection of the paper's agent patterns.

These fixtures omit some manuscript protocol, motif, and load-bearing-bond
annotations. They validate the displayed projection, not full manuscript
conformance; see docs/THEORY_CONFORMANCE.md and test_motif_semantics.py.
"""

from asm.formula import Formula, Bond, Coupling, Leaf, Containment, Gated


def L(sym):
    return Leaf(sym)


def test_retrieval_search_agent():
    # Figure 4: E_s-(G_c·W_m·(R_t+E_x)·(C_t+E_x))
    f = Formula(Bond(L("E_s"), (L("G_c"), L("W_m"), Coupling("R_t", "E_x"), Coupling("C_t", "E_x"))))
    assert f.notation() == "E_s-(G_c·W_m·(R_t+E_x)·(C_t+E_x))"


def test_read_write_react_agent():
    # Figure 5: E_s-(G_c·W_m·(R_t+E_x)·(C_t+E_x)·(W_t+E_x))
    f = Formula(
        Bond(
            L("E_s"),
            (L("G_c"), L("W_m"), Coupling("R_t", "E_x"), Coupling("C_t", "E_x"), Coupling("W_t", "E_x")),
        )
    )
    assert f.notation() == "E_s-(G_c·W_m·(R_t+E_x)·(C_t+E_x)·(W_t+E_x))"


def test_supervisor_pattern():
    # Figure 6: E_s-(G_c·W_m·(R_t+D_b)·(C_t+E_x))
    f = Formula(Bond(L("E_s"), (L("G_c"), L("W_m"), Coupling("R_t", "D_b"), Coupling("C_t", "E_x"))))
    assert f.notation() == "E_s-(G_c·W_m·(R_t+D_b)·(C_t+E_x))"


def test_model_based_planning_agent():
    # Figure 7: E_s-(G_c·W_m·(E_c-P_c)·(R_t+E_x)·(C_t+E_x)·(W_t+E_x))
    f = Formula(
        Bond(
            L("E_s"),
            (
                L("G_c"),
                L("W_m"),
                Bond(L("E_c"), (L("P_c"),)),
                Coupling("R_t", "E_x"),
                Coupling("C_t", "E_x"),
                Coupling("W_t", "E_x"),
            ),
        )
    )
    assert f.notation() == "E_s-(G_c·W_m·(E_c-P_c)·(R_t+E_x)·(C_t+E_x)·(W_t+E_x))"


def test_deep_agent_pattern():
    # Figure 8: E_s-(G_c·W_m·W_s·(R_t+F_s)·(W_t+F_s)·(C_t+E_x))
    f = Formula(
        Bond(
            L("E_s"),
            (
                L("G_c"),
                L("W_m"),
                L("W_s"),
                Coupling("R_t", "F_s"),
                Coupling("W_t", "F_s"),
                Coupling("C_t", "E_x"),
            ),
        )
    )
    assert f.notation() == "E_s-(G_c·W_m·W_s·(R_t+F_s)·(W_t+F_s)·(C_t+E_x))"


def test_plan_and_execute_agent():
    # Figure 9 bonds action selection to generative cognition. This test
    # checks element composition. The load-bearing bond on W_s and the
    # protocol surfaces are additional annotations in the paper.
    f = Formula(
        Bond(
            L("E_s"),
            (
                L("W_m"),
                L("W_s"),
                Bond(L("G_c"), (L("A_s"),)),
                Coupling("R_t", "E_x"),
                Coupling("W_t", "E_x"),
                Coupling("L_t", "C_e"),
            ),
        )
    )
    assert f.notation() == "E_s-(W_m·W_s·(G_c-A_s)·(R_t+E_x)·(W_t+E_x)·(L_t+C_e))"


def test_pii_deployment_equivalence():
    # Figure 3 (S1): both deployments share E_s-(G_c·W_m·(R_t+D_b)·(W_t+D_b))
    def make():
        return Formula(
            Bond(L("E_s"), (L("G_c"), L("W_m"), Coupling("R_t", "D_b"), Coupling("W_t", "D_b")))
        )

    shipping = make()
    medical = make()
    assert shipping.notation() == medical.notation() == "E_s-(G_c·W_m·(R_t+D_b)·(W_t+D_b))"


def test_effective_identity_after_middleware_redirect():
    # Figure 11 (S2): supervisor's declared no-write baseline gains W_t+D_b
    declared = Formula(Bond(L("E_s"), (L("G_c"), L("W_m"), Coupling("R_t", "D_b"), Coupling("C_t", "E_x"))))
    effective = Formula(
        Bond(
            L("E_s"),
            (L("G_c"), L("W_m"), Coupling("R_t", "D_b"), Coupling("C_t", "E_x"), Coupling("W_t", "D_b")),
        )
    )
    assert declared.notation() == "E_s-(G_c·W_m·(R_t+D_b)·(C_t+E_x))"
    assert effective.notation() == "E_s-(G_c·W_m·(R_t+D_b)·(C_t+E_x)·(W_t+D_b))"


def test_vacation_main_agent_formula():
    # Figure 10: main agent
    f = Formula(
        Bond(
            L("E_s"),
            (
                L("G_c"),
                L("W_m"),
                L("W_s"),
                Containment((Coupling("R_t", "F_s"), Coupling("W_t", "F_s"), Coupling("L_t", "C_e")), scope="sandbox"),
                Coupling("W_t", "D_b"),
                Coupling("C_t", "E_x"),
            ),
        )
    )
    assert f.notation() == "E_s-(G_c·W_m·W_s·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(W_t+D_b)·(C_t+E_x))"


def test_vacation_subagent_formula():
    # Figure 10: flights/hotel sub-agents
    f = Formula(
        Bond(
            L("E_s"),
            (
                L("G_c"),
                L("W_m"),
                Containment((Coupling("R_t", "F_s"), Coupling("W_t", "F_s"), Coupling("L_t", "C_e")), scope="sandbox"),
                Coupling("R_t", "E_x"),
                Gated(Coupling("W_t", "E_x")),
            ),
        )
    )
    assert f.notation() == "E_s-(G_c·W_m·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(R_t+E_x)·(W_t+E_x)[gated])"


def test_elements_deduplicated_and_ordered():
    f = Formula(Bond(L("E_s"), (L("G_c"), L("G_c"), Coupling("R_t", "E_x"))))
    symbols = [e.symbol for e in f.elements()]
    assert symbols == ["E_s", "G_c", "R_t", "E_x"]
