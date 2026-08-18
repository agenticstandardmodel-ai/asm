from asm.formula import Formula, Bond, Coupling, Leaf, Gated
from asm.identity import Composite, StructuralIdentity
from asm.requirements import NoCoupling, Contained, Gate, evaluate_all, diff


def test_no_write_requirement_pass_and_fail():
    declared = Formula(Bond(Leaf("E_s"), (Leaf("G_c"), Leaf("W_m"), Coupling("R_t", "D_b"), Coupling("C_t", "E_x"))))
    effective = Formula(
        Bond(
            Leaf("E_s"),
            (Leaf("G_c"), Leaf("W_m"), Coupling("R_t", "D_b"), Coupling("C_t", "E_x"), Coupling("W_t", "D_b")),
        )
    )
    d_id = StructuralIdentity(kind="declared")
    d_id.add(Composite("supervisor", declared))
    e_id = StructuralIdentity(kind="effective")
    e_id.add(Composite("supervisor", effective))

    req = [NoCoupling(operation="W_t")]
    d_results = evaluate_all(d_id, req)
    e_results = evaluate_all(e_id, req)
    assert d_results[0].satisfied is True
    assert e_results[0].satisfied is False


def test_gate_requirement():
    gated = Formula(Bond(Leaf("E_s"), (Leaf("G_c"), Gated(Coupling("W_t", "E_x")))))
    ungated = Formula(Bond(Leaf("E_s"), (Leaf("G_c"), Coupling("W_t", "E_x"))))

    si_gated = StructuralIdentity()
    si_gated.add(Composite("a", gated))
    si_ungated = StructuralIdentity()
    si_ungated.add(Composite("a", ungated))

    req = [Gate(operation="W_t")]
    assert evaluate_all(si_gated, req)[0].satisfied is True
    assert evaluate_all(si_ungated, req)[0].satisfied is False


def test_contained_requirement():
    from asm.formula import Containment

    contained = Formula(Bond(Leaf("E_s"), (Containment((Coupling("L_t", "C_e"),), scope="sandbox"),)))
    uncontained = Formula(Bond(Leaf("E_s"), (Coupling("L_t", "C_e"),)))

    si_c = StructuralIdentity()
    si_c.add(Composite("a", contained))
    si_u = StructuralIdentity()
    si_u.add(Composite("a", uncontained))

    req = [Contained(operation="L_t", scope="sandbox")]
    assert evaluate_all(si_c, req)[0].satisfied is True
    assert evaluate_all(si_u, req)[0].satisfied is False


def test_diff_detects_added_elements():
    declared = Formula(Bond(Leaf("E_s"), (Leaf("G_c"), Leaf("W_m"))))
    effective = Formula(Bond(Leaf("E_s"), (Leaf("G_c"), Leaf("W_m"), Coupling("W_t", "F_s"))))

    d_id = StructuralIdentity(kind="declared")
    d_id.add(Composite("agent", declared))
    e_id = StructuralIdentity(kind="effective")
    e_id.add(Composite("agent", effective))

    reports = diff(d_id, e_id)
    assert len(reports) == 1
    r = reports[0]
    assert r.drifted is True
    assert "F_s" in r.added_elements and "W_t" in r.added_elements
