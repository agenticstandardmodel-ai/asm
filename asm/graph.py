"""
Graph representation of structural identity.

Per Section 3.6: "The same structural identity can be visualized as a
graph, and a programmatic extractor may naturally store the representation
that way. However, the graph is an implementation of the structural
formula and boundary relationships rather than a second definition of
identity." This module builds that graph *from* a :class:`~asm.identity.StructuralIdentity`
— the formula/boundary representation stays the source of truth.

Node ids are namespaced per composite (``"main:E_s"``, ``"main:R_t#2"``
when an element symbol repeats within one composite) so that several
composites can be merged into a single graph.

Edge kinds:

* ``bond``        required internal relationship (``X-Y`` / ``X-(Y·Z)``)
* ``contains``    containment scope membership (``⟨...⟩_scope``)
* ``gate``        marks a coupling as gated
* ``input``       an input boundary into a composite (``I_k -> X``)
* ``delegates``   an ``A_2`` delegation edge between two composites
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

import networkx as nx

from asm.formula import Node, Leaf, Coupling, Motifs, Gated, Containment, Bond
from asm.identity import StructuralIdentity, Composite


@dataclass
class StructuralGraph:
    """A ``networkx.MultiDiGraph`` view of a :class:`StructuralIdentity`."""

    g: nx.MultiDiGraph = field(default_factory=nx.MultiDiGraph)

    # ------------------------------------------------------------------ build
    @classmethod
    def from_identity(cls, identity: StructuralIdentity) -> "StructuralGraph":
        sg = cls()
        for composite in identity:
            sg._add_composite(composite)
        for d in identity.delegations:
            source_root = sg._root_node_id(d.source)
            target_root = sg._root_node_id(d.target)
            if source_root and target_root:
                sg.g.add_edge(source_root, target_root, kind="delegates", label="A_2")
        return sg

    def _root_node_id(self, composite_name: str) -> Optional[str]:
        for n, data in self.g.nodes(data=True):
            if data.get("composite") == composite_name and data.get("is_root"):
                return n
        return None

    def _add_composite(self, composite: Composite) -> None:
        counters: dict[str, int] = {}

        def node_id(symbol: str) -> str:
            counters[symbol] = counters.get(symbol, 0) + 1
            suffix = "" if counters[symbol] == 1 else f"#{counters[symbol]}"
            return f"{composite.name}:{symbol}{suffix}"

        root_id = self._walk(composite.formula.root, composite.name, node_id, is_root=True)

        for ib in composite.input_boundaries:
            label = ib.notation().split("→")[0]
            in_id = f"{composite.name}:{label}"
            self.g.add_node(in_id, kind="boundary", composite=composite.name, label=label)
            self.g.add_edge(in_id, root_id, kind="input", label=label)

    def _walk(self, node: Node, composite: str, node_id, is_root: bool = False) -> str:
        if isinstance(node, Leaf):
            nid = node_id(node.symbol)
            self.g.add_node(
                nid, kind="element", symbol=node.symbol, composite=composite, is_root=is_root
            )
            return nid

        if isinstance(node, Coupling):
            nid = node_id(f"{node.operation}+{node.substrate}")
            self.g.add_node(
                nid,
                kind="coupling",
                symbol=node.operation,
                substrate=node.substrate,
                composite=composite,
                is_root=False,
                # Compatibility marker: False means no positive annotation,
                # not a proved absence of a gate. The nullable motif carries
                # that distinction explicitly in the JSON graph.
                gated=False,
                motifs={"propagation": None, "gating": None, "reversibility": None},
            )
            return nid

        if isinstance(node, Motifs):
            inner_id = self._walk(node.child, composite, node_id)
            self.g.nodes[inner_id]["motifs"] = node.to_dict()
            self.g.nodes[inner_id]["gated"] = node.gating == "gated"
            return inner_id

        if isinstance(node, Gated):
            member_ids = self._walk_all(node, composite, node_id)
            return member_ids[0] if member_ids else node_id("gate")

        if isinstance(node, Containment):
            # A Containment doesn't introduce its own graph node; each of
            # its members becomes a node in its own right, annotated
            # contained_in. It has no single id of its own to hand back —
            # callers that need every member (Bond, below) must use
            # _walk_all instead; this branch only exists so _walk's normal
            # one-node-in, one-id-out contract still holds for a Containment
            # reached outside that path (e.g. nested in a Gated).
            member_ids = self._walk_all(node, composite, node_id)
            return member_ids[0] if member_ids else node_id("scope")

        if isinstance(node, Bond):
            parent_id = self._walk(node.parent, composite, node_id, is_root=is_root)
            for child in node.children:
                for child_id in self._walk_all(child, composite, node_id):
                    self.g.add_edge(parent_id, child_id, kind="bond")
            return parent_id

        raise TypeError(f"Unknown formula node type: {type(node)!r}")  # pragma: no cover

    def _walk_all(self, node: Node, composite: str, node_id) -> list[str]:
        """Like ``_walk``, but returns every id a parent should bond to —
        one id for most node types, but every member's id for a
        Containment, since its members are separate graph nodes rather
        than one node the parent attaches to.

        Without this, a Bond with a Containment child could only ever draw
        one edge to it (whatever ``_walk`` happened to return), leaving
        every other member of a multi-coupling sandbox — e.g.
        ``⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox`` — as a node with no
        edge from E_s at all: present in the export, but visually and
        structurally disconnected from the identity it belongs to.
        """
        if isinstance(node, Gated):
            ids = self._walk_all(node.child, composite, node_id)
            for mid in ids:
                self.g.nodes[mid]["gated"] = True
                self.g.nodes[mid].setdefault("motifs", {})["gating"] = "gated"
            return ids
        if isinstance(node, Containment):
            ids: list[str] = []
            for child in node.children:
                for mid in self._walk_all(child, composite, node_id):
                    self.g.nodes[mid]["contained_in"] = node.scope
                    ids.append(mid)
            return ids
        return [self._walk(node, composite, node_id)]

    # ---------------------------------------------------------------- queries
    def nodes_by_kind(self, kind: str):
        return [n for n, d in self.g.nodes(data=True) if d.get("kind") == kind]

    def gated_nodes(self):
        return [n for n, d in self.g.nodes(data=True) if d.get("gated")]

    def contained_nodes(self, scope: Optional[str] = None):
        return [
            n
            for n, d in self.g.nodes(data=True)
            if d.get("contained_in") and (scope is None or d["contained_in"] == scope)
        ]

    # ---------------------------------------------------------------- export
    def to_json_dict(self) -> dict:
        return nx.readwrite.json_graph.node_link_data(self.g, edges="edges")

    def to_dot(self) -> str:
        from asm.render.dot import render_dot

        return render_dot(self)

    def to_mermaid(self) -> str:
        from asm.render.mermaid import render_mermaid

        return render_mermaid(self)
