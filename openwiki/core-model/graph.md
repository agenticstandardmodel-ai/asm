---
type: concept
title: Graph Representation (asm.graph)
description: How StructuralGraph builds a networkx.MultiDiGraph view of a StructuralIdentity, including edge kinds, node attributes for gating/containment, query helpers, and export entry points.
tags: [structural-identity, graph, networkx]
---

# Graph Representation (`asm.graph`)

Per Section 3.6 of the paper: "the graph is an implementation of the
structural formula and boundary relationships rather than a second
definition of identity." `asm.graph.StructuralGraph` builds a
`networkx.MultiDiGraph` *from* a [`StructuralIdentity`](boundary-and-identity.md)
— the [formula/boundary representation](formula.md) stays the source of
truth, and the graph is a derived, queryable, exportable view of it.

## Building the graph: `StructuralGraph.from_identity`

```python
@dataclass
class StructuralGraph:
    g: nx.MultiDiGraph = field(default_factory=nx.MultiDiGraph)

    @classmethod
    def from_identity(cls, identity: StructuralIdentity) -> "StructuralGraph":
        ...
```

`from_identity` adds every composite's tree via `_add_composite`, then adds
one `delegates` edge per `Delegation` in the identity, connecting each
delegation's *root node* (found via `_root_node_id`, which scans for the
node tagged `is_root=True` belonging to that composite). If either side of a
`Delegation` names a composite that isn't in the identity (or whose root
somehow isn't tagged `is_root=True`), `_root_node_id` returns `None` and the
`if source_root and target_root:` guard **silently skips** that delegation
edge — `asm.boundary.Delegation` itself does not validate that `source`/
`target` correspond to real composite names, so a typo in an adapter's
`identity.delegate(...)` call fails silently at the graph layer rather than
raising.

### Node IDs are namespaced per composite

`_add_composite` builds a local `node_id(symbol)` closure with a
per-composite `counters` dict, so repeating a symbol within one composite
(e.g. two `R_t` couplings) gets disambiguated node IDs like `"main:R_t"` and
`"main:R_t#2"`. This namespacing is what lets several composites be merged
into a single graph without ID collisions.

### `_walk`: formula tree → graph nodes/edges

`_walk(node, composite, node_id, is_root)` recursively converts each
[formula node type](formula.md#node-types) into graph nodes/attributes:

| Formula node | Graph representation |
|---|---|
| `Leaf(symbol)` | one node, `kind="element"`, `symbol=<symbol>` |
| `Coupling(op, sub)` | one node, `kind="coupling"`, `symbol=<op>`, `substrate=<sub>`, `gated=False` |
| `Gated(child)` | walks `child`, then sets `gated=True` **on the child's node** — no separate node or edge is created for the gate |
| `Containment(children, scope)` | walks each child, then sets `contained_in=<scope>` **on each child's node** — containment does not introduce its own node |
| `Bond(parent, children)` | walks `parent`, walks each child, adds a `kind="bond"` edge from the parent's node ID to each child's node ID |

**Edge kinds actually present in the built graph are only `bond`, `input`,
and `delegates`.** `Containment` and `Gated` never call `add_edge` — they
mark existing nodes with the `contained_in` / `gated` **attributes**
instead. (The module's own docstring lists "contains" and "gate" as if they
were edge kinds; that docstring does not match the implementation — treat
this page, not the docstring, as authoritative.) `_add_composite` also adds
one `kind="input"` edge per `InputBoundary`, from a synthesized boundary
node (`kind="boundary"`) to the composite's root node.

```mermaid
flowchart TB
    subgraph mainagent [main-agent]
        Es["E_s (is_root)"]
        Gc["G_c"]
        Wm["W_m"]
        Ws["W_s"]
        RtFs["R_t+F_s (contained_in=sandbox)"]
        WtFs["W_t+F_s (contained_in=sandbox)"]
        LtCe["L_t+C_e (contained_in=sandbox)"]
        WtDb["W_t+D_b"]
        CtEx["C_t+E_x"]
        Iext(["I_ext"])
    end
    Iext -->|input| Es
    Es -->|bond| Gc
    Es -->|bond| Wm
    Es -->|bond| Ws
    Es -->|bond| RtFs
    Es -->|bond| WtFs
    Es -->|bond| LtCe
    Es -->|bond| WtDb
    Es -->|bond| CtEx
```

## Query helpers

* `nodes_by_kind(kind)` — all node IDs whose `kind` attribute matches
  (`"element"`, `"coupling"`, or `"boundary"`).
* `gated_nodes()` — all node IDs with `gated=True`.
* `contained_nodes(scope=None)` — all node IDs with a `contained_in`
  attribute, optionally filtered to a specific scope name.

These are what [governance requirements](../governance/requirements-and-drift.md)
(`Contained`) and the extraction test suite check against, rather than
walking the formula tree by hand.

## `_walk_all`: ensuring every `Containment` member gets a bond edge

The `_walk` method handles most formula nodes, but `Containment` requires
special care: a containment doesn't introduce its own node; its members are
separate graph nodes. When a `Bond` parent has a `Containment` child, the
parent must get an edge to **every** member, not just the first one.

```python
def _walk_all(self, node: Node, composite: str, node_id) -> list[str]:
    """Returns every id a parent should bond to — one id for most node types,
    but every member's id for a Containment."""
    if isinstance(node, Containment):
        ids: list[str] = []
        for child in node.children:
            for mid in self._walk_all(child, composite, node_id):
                self.g.nodes[mid]["contained_in"] = node.scope
                ids.append(mid)
        return ids
    return [self._walk(node, composite, node_id)]
```

`_walk` is used for single-id lookup (its one-node-in, one-id-out contract);
`_walk_all` is called by `Bond` to get every id to attach to. For a
`Containment((Coupling("R_t", "F_s"), Coupling("W_t", "F_s"), Coupling("L_t",
"C_e")), scope="sandbox")` under `E_s`, every member — `R_t+F_s`, `W_t+F_s`,
and `L_t+C_e` — now gets its own bond edge from `E_s`.

**Regression test:** `tests/test_graph.py::test_multi_member_containment_all_get_edges_from_parent`
pins the invariant that every contained member is reachable by bond from
the parent; the vacation fixture (`tests/fixtures/vacation_agent.py`) has a
3-member sandbox and would silently lose 2 of 3 edges without this fix.

## Export entry points

`StructuralGraph` hands rendering off to [`asm.render`](../render/graph-export.md):

* `to_json_dict()` — `nx.readwrite.json_graph.node_link_data(self.g,
  edges="edges")`, used by nothing in the current CLI surface but available
  for programmatic consumers.
* `to_dot()` — delegates to `asm.render.dot.render_dot(self)`.
* `to_mermaid()` — delegates to `asm.render.mermaid.render_mermaid(self)`.

`asm extract --format mermaid|dot` (see [CLI](../cli.md)) constructs a
`StructuralGraph.from_identity(identity)` and calls these directly.

## Focused tests

`tests/test_graph.py` builds small formulas by hand (bypassing extraction)
to test the graph layer in isolation:

* `test_graph_node_and_edge_counts` — a retrieval-search composite (`E_s`,
  `G_c`, `W_m`, `R_t+E_x`, `C_t+E_x`, one input boundary) produces exactly 6
  nodes and 5 edges (4 `bond` + 1 `input`), pinning the no-extra-nodes
  invariant for containment/gating.
* `test_gated_and_contained_flags` — proves gating and containment surface
  as node **attributes** (`sg.g.nodes[n]["gated"]`, `["contained_in"]`), not
  as distinct edge kinds — the direct evidence for the edge-kind correction
  above.
* `test_multiple_composites_and_delegation` — a `delegates` edge connects
  exactly the two composites' `is_root=True` nodes.
* `test_export_formats_are_nonempty` — `to_dot()`/`to_mermaid()` produce
  non-empty text containing `"digraph"`/`"flowchart"`, and `to_json_dict()`
  has a non-empty `"nodes"` key.

## Validation

```bash
pytest -q tests/test_graph.py
```

## Related pages

* [Structural Formula](formula.md) — the tree `_walk` consumes.
* [Boundary and Identity](boundary-and-identity.md) — the `StructuralIdentity`/`Composite` objects `from_identity` consumes.
* [Requirements and Drift](../governance/requirements-and-drift.md) — the `Contained` requirement built on `contained_in`/`_walk`.
* [Graph Export](../render/graph-export.md) — the DOT/Mermaid renderers `to_dot()`/`to_mermaid()` call into.
