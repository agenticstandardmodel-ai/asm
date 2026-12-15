"""Exact comparison of represented agent structure, apart from provenance.

This is graph isomorphism, not a source-location fingerprint, behavioral
equivalence proof, or a Weisfeiler-Lehman/hash equality heuristic. Unexamined
fields qualify the result even when the known projections match.
"""

from __future__ import annotations

import ast
from collections import Counter
from dataclasses import dataclass
from typing import TYPE_CHECKING

import networkx as nx

from asm.formula import Bond, Containment, Coupling, Gated, Leaf, Motifs
from asm.identity import StructuralIdentity
from asm.elements import ELEMENTS

if TYPE_CHECKING:
    from asm.agents import AgentDefinition


@dataclass(frozen=True)
class StructuralComparison:
    """A comparison of the supplied structural models, not their executions.

    ``unknown`` can accompany either value of ``known_structure_equal``.
    A supported difference is a difference in the represented portion; open
    coverage may still prevent a conclusion about the complete agents.
    """

    status: str
    known_structure_equal: bool
    reasons: tuple[str, ...]
    unknowns: tuple[str, ...] = ()

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "known_structure_equal": self.known_structure_equal,
            "reasons": list(self.reasons),
            "unknowns": list(self.unknowns),
            "scope": "represented_agent_structure",
            "provenance_compared": False,
            "runtime_equivalence": "not_assessed",
        }


def _unwrap(value):
    if isinstance(value, StructuralIdentity):
        return value, None
    from asm.agents import AgentDefinition

    if isinstance(value, AgentDefinition):
        return value.identity, value
    raise TypeError("Expected an AgentDefinition or StructuralIdentity")


class _Projection:
    def __init__(self, value):
        self.identity, self.definition = _unwrap(value)
        self.graph = nx.MultiDiGraph()
        self.unknowns: set[str] = set()
        self.composites = {}
        self.couplings = {}
        self.scopes = {}
        for diagnostic in self.identity.diagnostics:
            self.unknowns.add(f"coverage:{diagnostic.subject}:{diagnostic.reason}")
        if not self.identity.composites:
            self.unknowns.add("empty_agent_inventory")
        for name in self.identity.composites:
            self.composites[name] = self.node(("composite",))
        for name, composite in self.identity.composites.items():
            owner = self.composites[name]
            self.couplings[name] = []
            roots = self.walk(composite.formula.root, name)
            for root in roots:
                self.edge(owner, root, "formula_root")
            for boundary in composite.input_boundaries:
                # Interface class and target element are structural. Composite
                # names, where used as a target, are resolved as references.
                target = (self.composites.get(boundary.target)
                          if boundary.target not in ELEMENTS else None)
                incoming = self.node(("input", boundary.source,
                                      "composite" if target is not None else boundary.target))
                self.edge(owner, incoming, "input_boundary")
                if target is not None:
                    self.edge(incoming, target, "targets_composite")
            self.configuration(composite.metadata.get("configuration"))
        for relation in self.identity.delegations:
            source = self.composites.get(relation.source)
            target = self.composites.get(relation.target)
            if source is None or target is None:
                self.unknowns.add("unresolved_delegation_owner")
                continue
            self.edge(source, target, "delegates:A_2")
        for name, composite in self.identity.composites.items():
            self.tools(name, composite.metadata)
        if self.definition is not None:
            self.configuration(getattr(self.definition, "configuration", None))
            if self.definition.conditional:
                # Line numbers locate source, not structure. A source branch
                # marker does not supply the semantics of its predicate.
                self.unknowns.add("construction_condition_not_resolved")
            for row in self.definition.coverage:
                if row.get("status") == "unknown" and row.get("area") not in {
                    "host", "inventory", "outcome", "dependencies",
                }:
                    self.unknowns.add(f"coverage:{row.get('area')}:{row.get('reason')}")

    def node(self, color):
        ident = len(self.graph)
        self.graph.add_node(ident, color=color)
        return ident

    def edge(self, source, target, relation):
        self.graph.add_edge(source, target, relation=relation)

    def walk(self, node, owner, motifs=None):
        if isinstance(node, Gated):
            values = dict(motifs or {})
            values["gating"] = "gated"
            return self.walk(node.child, owner, values)
        if isinstance(node, Motifs):
            values = node.to_dict()
            values.update({key: value for key, value in (motifs or {}).items() if value is not None})
            return self.walk(node.child, owner, values)
        if isinstance(node, Leaf):
            return [self.node(("element", node.symbol, (motifs or {}).get("gating")))]
        if isinstance(node, Coupling):
            values = {key: (motifs or {}).get(key) for key in ("propagation", "gating", "reversibility")}
            for dimension, value in values.items():
                if value is None and (dimension != "reversibility" or node.operation == "W_t"):
                    self.unknowns.add(f"unexamined_motif:{dimension}:{node.operation}+{node.substrate}")
            ident = self.node(("coupling", node.operation, node.substrate,
                               tuple(values.items()), None))
            self.couplings[owner].append(ident)
            return [ident]
        if isinstance(node, Bond):
            parents = self.walk(node.parent, owner, motifs)
            for child in node.children:
                for target in self.walk(child, owner, motifs):
                    for source in parents:
                        self.edge(source, target, "required_bond")
            return parents
        if isinstance(node, Containment):
            # Scope names identify sharing locally, but renaming a boundary
            # does not change its containment relationships.
            key = (owner, node.scope)
            if key not in self.scopes:
                self.scopes[key] = self.node(("containment_scope",))
                self.edge(self.composites[owner], self.scopes[key], "owns_scope")
            members = []
            for child in node.children:
                for member in self.walk(child, owner, motifs):
                    self.edge(self.scopes[key], member, "contains")
                    members.append(member)
            return members
        raise TypeError(f"Unsupported formula node: {type(node).__name__}")

    def configuration(self, configuration):
        if not configuration:
            return
        status = configuration.get("status")
        if status not in {"supplied", "resolved", "closed"}:
            self.unknowns.add(f"configuration:{status or 'unknown'}")
        profiles = configuration.get("framework_profiles")
        if profiles is not None and profiles not in {"expanded", "resolved", "not_applicable"}:
            self.unknowns.add(f"framework_profiles:{profiles}")
        # Parameter names, model identifiers and source locations are not
        # architectural elements. Their resolved structural consequences are
        # compared in the formula; unsupported consequences remain unknown.

    def conditions(self, row):
        sites = row.get("sites")
        if not sites:
            if row.get("conditional") is False:
                return ("unconditional",)
            self.unknowns.add("effect_conditions_unexamined")
            return ("unexamined",)
        alternatives = set()
        for site in sites:
            conditions = site.get("conditions", [])
            if not conditions and not site.get("conditional"):
                # Multiple source witnesses for the same owned operation do
                # not create extra independently callable capabilities.
                return ("unconditional",)
            if not conditions:
                self.unknowns.add("effect_conditions_unexamined")
                alternatives.add((("unexamined",),))
                continue
            branch = []
            for condition in conditions:
                expression = condition.get("expression")
                outcome = condition.get("outcome")
                try:
                    tree = ast.parse(expression, mode="eval")
                    expression = ast.dump(tree, include_attributes=False)
                except (SyntaxError, TypeError, ValueError):
                    self.unknowns.add("unparsed_effect_condition")
                    expression = repr(expression)
                # Alpha-renaming or logical equivalence of predicates is not
                # guessed. Matching syntax is still not a closed proof of the
                # condition's configuration-dependent meaning.
                self.unknowns.add("effect_condition_semantics_not_resolved")
                branch.append((expression, repr(outcome)))
            alternatives.add(tuple(branch))
        return ("conditional", tuple(sorted(alternatives)))

    def tools(self, owner, metadata):
        rows = metadata.get("capability_basis", [])
        coverage = metadata.get("tool_effect_coverage", [])
        if not isinstance(rows, list) or not isinstance(coverage, list):
            self.unknowns.add("unsupported_capability_metadata")
            return
        available = list(self.couplings[owner])
        groups = {}
        names = {}
        correspondence = nx.Graph()
        owned_effects = set()

        def neighborhood(item):
            # Only formula topology participates. Previously attached tool
            # records must not make later rows appear less interchangeable.
            structural = {"required_bond", "contains", "formula_root"}
            return (self.graph.nodes[item]["color"],
                    Counter((source, data["relation"]) for source, _, data in self.graph.in_edges(item, data=True)
                            if data["relation"] in structural),
                    Counter((target, data["relation"]) for _, target, data in self.graph.out_edges(item, data=True)
                            if data["relation"] in structural))

        def group(row):
            actual_owner = row.get("owner", owner)
            if actual_owner not in self.composites:
                self.unknowns.add("unresolved_tool_owner")
                actual_owner = owner
            if actual_owner != owner:
                self.unknowns.add("capability_owner_mismatch")
            key = row.get("invocation_group") or row.get("tool_id") or row.get("tool")
            if key is None:
                self.unknowns.add("tool_invocation_group_unresolved")
                key = ("unresolved", len(groups))
            scoped = (actual_owner, key)
            if scoped not in groups:
                groups[scoped] = self.node(("callable_tool",))
                self.edge(self.composites[actual_owner], groups[scoped], "exposes_tool")
            if row.get("tool") is not None:
                names.setdefault(row["tool"], set()).add(scoped)
            return groups[scoped]

        for row in rows:
            if not isinstance(row, dict):
                self.unknowns.add("unsupported_capability_metadata")
                continue
            invocation = group(row)
            if row.get("needs_review") or row.get("operation_basis") == "heuristic" or row.get("substrate_basis") == "heuristic":
                self.unknowns.add("heuristic_capability_requires_review")
            operation, substrate = row.get("operation"), row.get("substrate")
            motifs = row.get("motifs", {})
            gating = motifs.get("gating")
            if gating is None and row.get("gate", {}).get("status") == "configured":
                gating = "gated"
            matches = [item for item in available
                       if self.graph.nodes[item]["color"][1:3] == (operation, substrate)
                       and (gating is None or dict(self.graph.nodes[item]["color"][3])["gating"] == gating)
                       and all(value is None or dict(self.graph.nodes[item]["color"][3]).get(dimension) == value
                               for dimension, value in motifs.items())]
            # Keep the owned effect separate from its formula projection. The
            # AST has no effect IDs, so repeated positions can be ambiguous.
            # Edges record every compatible position, not a guessed pairing
            # selected by metadata order. Callable grouping stays explicit.
            effect = self.node(("owned_effect", operation, substrate, self.conditions(row)))
            owned_effects.add(effect)
            correspondence.add_node(effect, bipartite=0)
            if not matches:
                self.unknowns.add("capability_not_mapped_to_formula")
            else:
                if len(matches) > 1:
                    first = neighborhood(matches[0])
                    if any(neighborhood(item) != first for item in matches[1:]):
                        # Matching repeated effects in different structural
                        # positions needs an ownership witness. A source-list
                        # ordinal is not such a witness.
                        self.unknowns.add("ambiguous_tool_effect_ownership")
                for match in matches:
                    self.edge(effect, match, "compatible_formula_effect")
                    correspondence.add_node(match, bipartite=1)
                    correspondence.add_edge(effect, match)
            self.edge(invocation, effect, "exposes_effect")
        if owned_effects:
            matching = nx.algorithms.bipartite.maximum_matching(correspondence, top_nodes=owned_effects)
            if any(effect not in matching for effect in owned_effects):
                self.unknowns.add("capability_formula_multiplicity_inconsistent")
        for row in coverage:
            if not isinstance(row, dict):
                self.unknowns.add("unsupported_effect_coverage")
                continue
            group(row)
            if row.get("complete") is not True:
                self.unknowns.add("tool_effect_inventory_incomplete")
            for reason in row.get("unknowns", []):
                self.unknowns.add(f"tool_effect:{reason}")
        for tool in metadata.get("tools", []):
            if isinstance(tool, dict):
                tool = tool.get("public_name") or tool.get("name") or tool.get("tool")
            if not isinstance(tool, str):
                self.unknowns.add("unresolved_tool_inventory")
                continue
            if tool not in names:
                group({"tool": tool})
                # Explicit registration without an effect-coverage record
                # cannot establish an empty capability inventory.
                self.unknowns.add("registered_tool_effects_unexamined")
        for reference in metadata.get("tool_references", []):
            if reference.get("status") != "resolved":
                self.unknowns.add("unresolved_tool_reference")
        if metadata.get("review"):
            self.unknowns.add("capability_review_pending")


def compare_agent_structures(
    left: AgentDefinition | StructuralIdentity,
    right: AgentDefinition | StructuralIdentity,
) -> StructuralComparison:
    """Compare exact labeled topology, ownership and callable effect groups.

    Renaming agents/tools, moving source files, aliases and reordering
    independent declarations do not participate in the match. Conditions are
    retained as bounded syntax and remain semantically unassessed; arbitrary
    predicate refactoring is not proved equivalent. The API never executes the
    input agents or compares source-evidence IDs as structural identity.
    """
    before, after = _Projection(left), _Projection(right)

    def same_edges(a, b):
        return Counter(data["relation"] for data in a.values()) == Counter(data["relation"] for data in b.values())

    equal = nx.is_isomorphic(before.graph, after.graph,
                             node_match=lambda a, b: a["color"] == b["color"],
                             edge_match=same_edges)
    unknowns = tuple(sorted([*("left:" + item for item in before.unknowns),
                             *("right:" + item for item in after.unknowns)]))
    reasons = ["known_structure_matches" if equal else "supported_difference"]
    if unknowns:
        reasons.append("incomplete_or_unexamined_structure")
    return StructuralComparison("unknown" if unknowns else "equivalent" if equal else "different",
                                equal, tuple(reasons), unknowns)
