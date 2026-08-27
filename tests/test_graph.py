from asm.formula import Formula, Bond, Coupling, Leaf, Containment, Gated
from asm.identity import Composite, StructuralIdentity
from asm.boundary import InputBoundary
from asm.graph import StructuralGraph


def _retrieval_composite(name="agent"):
    f = Formula(
        Bond(Leaf("E_s"), (Leaf("G_c"), Leaf("W_m"), Coupling("R_t", "E_x"), Coupling("C_t", "E_x")))
    )
    return Composite(name, f, input_boundaries=[InputBoundary()])


def test_graph_node_and_edge_counts():
    si = StructuralIdentity()
    si.add(_retrieval_composite())
    sg = StructuralGraph.from_identity(si)
    # E_s, G_c, W_m, R_t+E_x, C_t+E_x, I_ext boundary = 6 nodes
    assert sg.g.number_of_nodes() == 6
    # 4 bond edges (Es->Gc, Es->Wm, Es->coupling, Es->coupling) + 1 input edge
    assert sg.g.number_of_edges() == 5


def test_gated_and_contained_flags():
    f = Formula(
        Bond(
            Leaf("E_s"),
            (
                Leaf("G_c"),
                Leaf("W_m"),
                Containment((Coupling("R_t", "F_s"),), scope="sandbox"),
                Gated(Coupling("W_t", "E_x")),
            ),
        )
    )
    si = StructuralIdentity()
    si.add(Composite("agent", f))
    sg = StructuralGraph.from_identity(si)

    gated = sg.gated_nodes()
    assert len(gated) == 1
    assert sg.g.nodes[gated[0]]["symbol"] == "W_t"

    contained = sg.contained_nodes("sandbox")
    assert len(contained) == 1
    assert sg.g.nodes[contained[0]]["symbol"] == "R_t"


def test_multi_member_containment_all_get_edges_from_parent():
    """Regression: a Containment with more than one member used to return
    only its first member's id, so Bond's loop drew exactly one edge to
    the containment regardless of how many members it actually had —
    every other member became a node with no edge from E_s at all. The
    paper's own vacation-planning fixture has a 3-member sandbox
    (R_t+F_s, W_t+F_s, L_t+C_e) and silently lost 2 of the 3 edges."""
    f = Formula(
        Bond(
            Leaf("E_s"),
            (
                Leaf("G_c"),
                Containment(
                    (Coupling("R_t", "F_s"), Coupling("W_t", "F_s"), Coupling("L_t", "C_e")),
                    scope="sandbox",
                ),
            ),
        )
    )
    si = StructuralIdentity()
    si.add(Composite("agent", f))
    sg = StructuralGraph.from_identity(si)

    contained = sg.contained_nodes("sandbox")
    assert len(contained) == 3

    es = [n for n, d in sg.g.nodes(data=True) if d.get("symbol") == "E_s"][0]
    bond_targets = {
        v for u, v, d in sg.g.edges(data=True) if u == es and d.get("kind") == "bond"
    }
    # every sandboxed member must be directly reachable from E_s, not just
    # the first one Containment happened to walk
    assert set(contained) <= bond_targets
    assert bond_targets == {n for n, d in sg.g.nodes(data=True) if d.get("symbol") in ("G_c", "R_t", "W_t", "L_t")}


def test_multiple_composites_and_delegation():
    si = StructuralIdentity()
    si.add(_retrieval_composite("main"))
    si.add(_retrieval_composite("sub"))
    si.delegate("main", "sub")
    sg = StructuralGraph.from_identity(si)

    delegation_edges = [
        (u, v) for u, v, d in sg.g.edges(data=True) if d.get("kind") == "delegates"
    ]
    assert len(delegation_edges) == 1
    u, v = delegation_edges[0]
    assert sg.g.nodes[u]["composite"] == "main" and sg.g.nodes[u]["is_root"]
    assert sg.g.nodes[v]["composite"] == "sub" and sg.g.nodes[v]["is_root"]


def test_export_formats_are_nonempty():
    si = StructuralIdentity()
    si.add(_retrieval_composite())
    sg = StructuralGraph.from_identity(si)
    assert "digraph" in sg.to_dot()
    assert "flowchart" in sg.to_mermaid()
    data = sg.to_json_dict()
    assert data["nodes"]
