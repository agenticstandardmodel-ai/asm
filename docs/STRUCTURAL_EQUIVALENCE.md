# Comparing agent structure across refactoring

`compare_agent_structures()` compares the represented structure of two
`AgentDefinition` or `StructuralIdentity` objects. It separates source provenance
from architecture and retains uncertainty. It does not execute an agent, prove
equivalent behavior for all inputs, or turn identical partial formulas into a
claim of complete agent equivalence.

```python
from asm import analyze_agents, compare_agent_structures

before = analyze_agents("before/agent.py", root="before", select="build_agent")
after = analyze_agents("after/moved.py", root="after", select="make_agent")
comparison = compare_agent_structures(before.definitions[0], after.definitions[0])
print(comparison.to_dict())
```

## Result contract

| Known structural projection | Remaining unknowns | `status` |
| --- | --- | --- |
| Equal | None in the supplied models | `equivalent` |
| Different | None in the supplied models | `different` |
| Equal or different | Any unresolved or unexamined structure | `unknown` |

`known_structure_equal` always reports the exact comparison of the represented
portion. `reasons` contains `known_structure_matches` or `supported_difference`;
it also contains `incomplete_or_unexamined_structure` when appropriate. `unknowns`
records coverage gaps, heuristic capabilities, unresolved effect ownership,
unexpanded profiles, unbound configuration, conditions whose meaning is not
resolved, and omitted applicable motifs.

For example, adding a supported write changes `known_structure_equal` to `False`.
If the earlier tool inventory was incomplete, the overall status remains
`unknown`: the comparison cannot prove the earlier agent lacked a write that
the extractor had not recovered. The supported difference remains visible.

Even when `identity.complete` is true, an unexamined propagation/gating motif or
write-reversibility motif can keep this comparison unknown. The source-coverage
flag means that recognized references were resolved; it does not fill omitted
theoretical dimensions. Complete authored models can be compared, but their
supplied assertions remain the model author's responsibility. `equivalent`
applies to those represented models, not independently verified deployments.

## What participates in the comparison

| Retained as structural information | Excluded as incidental provenance |
| --- | --- |
| Elements, required-bond topology and multiplicity | File paths, source lines and evidence IDs |
| Operation/substrate pairs and explicit motifs | Python function/class names and constructor ordinals |
| Per-agent ownership and delegation direction | Agent and tool labels once their bindings/ownership are represented |
| Groups of effects exposed through the same callable | Declaration order and ordering of independent formula children |
| Containment membership and which effects share a scope | A containment scope's local name |
| Input surface class and its represented target | Framework/package names by themselves |
| Supported effect-condition syntax | Formatting and source-line positions of that syntax |

One tool exposing both `R_t+F_s` and `W_t+F_s` differs from two independent tools
exposing one operation each, even if their displayed condensed formula strings
match. Ownership is recovered from `capability_basis`, `tool_effect_coverage`
and the resolved tool inventory when those records are supplied. A source
registration with no effect coverage remains unknown; it does not become an
empty tool. Repeated indistinguishable coupling positions are compared
symmetrically. Ambiguous ownership across different positions retains every
compatible position and is reported explicitly, without selecting an assignment
by metadata order. A matching feasibility check detects inconsistent effect
multiplicity.

`Gated(Coupling(...))` and `Motifs(Coupling(...), gating="gated")` have the same
gating meaning. Omitted dimensions remain unexamined in both forms. Separate
`Containment` groups with the same local scope name share a boundary; changing
that name consistently preserves the relation, while splitting it into two
distinct scopes changes the represented structure.

Configuration parameter names and model identifiers are evidence of how a
construction was selected, not additional elements. Their resolved structural
consequences participate in comparison. Unbound parameters and unexpanded
profiles prevent an unsupported complete-equivalence claim.

## Exact topology and bounded refactoring support

The implementation uses exact labeled `MultiDiGraph` isomorphism, including edge
multiplicity. It does not use a hash or a graph-coloring digest as proof of
identity. There is deliberately no new canonical identity hash whose collisions
could silently equate different structures.

Tests cover source moves, imported aliases, tool/agent renaming and independent
declaration reordering. They also cover changes to effects, gates, callable
grouping, containment sharing, multiplicity and delegation topology, including
regular graphs with identical node/edge counts but different connectivity.

Arbitrary predicate refactoring is outside this contract. Source expressions in
effect conditions are retained as normalized syntax, with variable names intact.
ASM does not guess that `enabled` and `flag` mean the same thing or prove logical
equivalence after rewriting a guard. Matching conditional syntax still leaves
its configuration-dependent meaning unexamined. This limit is visible in
`unknowns`, rather than concealed by erasing the conditions.

The legacy `requirements.diff()` retains its existing string-based comparison
contract. This API is a separate comparison path; it does not silently change
the meaning of existing snapshot or diff results. See
[the focused equivalence tests](../tests/test_structural_equivalence.py) and
[the theory conformance matrix](THEORY_CONFORMANCE.md).
