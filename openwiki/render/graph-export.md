---
type: concept
title: Graph Export - Mermaid and Graphviz DOT (asm.render)
description: How render_mermaid and render_dot turn a StructuralGraph into Mermaid flowchart and Graphviz DOT text, including the composite-as-subgraph structure and gated/contained visual markers.
tags: [render, mermaid, graphviz, dot, visualization]
---

# Graph Export (`asm.render`)

`asm.render` has two sibling modules, each rendering a
[`StructuralGraph`](../core-model/graph.md) to a different text format.
Neither module depends on the other; both are called only through
`StructuralGraph.to_mermaid()` / `StructuralGraph.to_dot()`, which in turn
back [`asm extract --format mermaid|dot`](../cli.md).

## Shared structure: one subgraph per composite

Both renderers group nodes by their `composite` attribute (falling back to
`"boundary"` for nodes without one) and emit one visual grouping per
composite — a Mermaid `subgraph` block or a DOT `cluster_<name>` subgraph —
so a multi-agent deployment's exported graph visually separates the
top-level agent from each delegated sub-agent, matching how
[`StructuralGraph._add_composite`](../core-model/graph.md#building-the-graph-structuralgraphfrom_identity)
namespaces nodes per composite in the first place.

## `asm.render.mermaid.render_mermaid`

Produces a `flowchart LR` (left-to-right) Mermaid diagram:

* `_safe_id(n)` sanitizes node/edge IDs by replacing any non-alphanumeric/
  underscore character with `_`, since Mermaid node IDs can't contain
  arbitrary characters (a composite name or coupling label can contain `+`,
  `·`, etc.).
* Boundary nodes render as a rounded/stadium shape: `id(["label"])`.
* Coupling nodes render as a rectangle with `operation+substrate` as the
  label: `id["R_t+F_s"]`.
* All other element nodes render as a circle: `id(("G_c"))`.
* A `gated=True` node gets `" [gated]"` appended to its label text (no shape
  change).
* Edges map `kind` to arrow style: `bond` → `---` (plain line), `delegates`
  → `-.A2.->` (dotted, labeled), `input` → `-.->` (dotted), anything else →
  `-->` (solid arrow, not currently reachable since only these three edge
<!-- openwiki: broken internal link [../core-model/graph.md#_walk-formula-tree-graph-nodesedges] heading anchor "_walk-formula-tree-graph-nodesedges" does not exist in "../core-model/graph.md". Fix the href or restore the target, then delete this comment. -->
  kinds exist — see [Graph Representation](../core-model/graph.md#_walk-formula-tree-graph-nodesedges)).

## `asm.render.dot.render_dot`

Produces a `digraph structural_identity { rankdir=LR; ... }` Graphviz
document:

* **`GROUP_COLOR`** maps each element symbol to a hex color following the
  paper's Figure 1 legend: cognition (`G_c`/`E_c`/`P_c`) orange/brown
  `#B5501C`; retention (`S_s`/`W_m`/`E_m`/`S_m`/`P_m`) green `#178A63`;
  state (`E_s`/`W_s`/`C_p`) purple `#5F55C4`; operation/direction
  (`R_t`/`W_t`/`L_t`/`C_t`/`A_s`) magenta/red `#B23A63`; infrastructure
  (`C_e`/`F_s`/`D_b`/`E_x`) blue `#2A6FB0`.
* `_label(data)` builds each node's DOT label the same way the Mermaid
  renderer does (`operation+substrate` for couplings, bare symbol
  otherwise), appending a literal `\n[gated]` line for gated nodes.
* Each node gets `shape=box` (couplings) or `shape=ellipse` (everything
  else), filled with a `<color>22`-alpha version of its group color, and
  **`peripheries=2`** (a double border) when the node has a `contained_in`
  attribute — this is the only visual signal of containment in the DOT
  output (Mermaid has no equivalent marker; containment is currently only
  visible as node grouping/labels, not a distinct shape, in the Mermaid
  renderer).
* Boundary nodes get a fixed CDS ("card"/input-symbol) shape with a
  gold-ish fill (`#B8860B22`).
* `EDGE_STYLE` gives `bond` a solid gray line, `input` a dashed gold line,
  and `delegates` a dashed gold line with a heavier `penwidth` (`1.6`) — the
  same `bond`/`input`/`delegates` edge kinds documented in [Graph
  Representation](../core-model/graph.md).

## Focused tests

`tests/test_graph.py::test_export_formats_are_nonempty` is the only direct
test of this module: it builds a small retrieval-search composite, converts
it to a `StructuralGraph`, and asserts `"digraph"` appears in `to_dot()`'s
output and `"flowchart"` appears in `to_mermaid()`'s output — a
smoke-level check that both renderers run end-to-end without erroring,
rather than asserting exact output text (rendering is otherwise exercised
indirectly whenever the CLI's `--format mermaid`/`--format dot` paths are
used, e.g. by `examples/extract_vacation.py`, which prints a Mermaid graph
for the vacation-planning `effective` identity).

## Validation

```bash
pytest -q tests/test_graph.py -k export_formats
asm extract tests/fixtures/vacation_agent.py --format mermaid
asm extract tests/fixtures/vacation_agent.py --format dot
```

## Related pages

* [Graph Representation](../core-model/graph.md) — the `StructuralGraph` object these renderers consume, including which edge kinds and node attributes actually exist.
* [CLI](../cli.md) — `asm extract --format mermaid|dot`, the primary user-facing entry point to this module.
