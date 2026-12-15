# Independent review of structural comparison

Reviewed December 14, 2026. This was a bounded review of
`compare_agent_structures` covering callable effect groups, underlying-agent
ownership, gate placement, delegation, and independent reordering. The
comparison implementation was reviewed separately from its author. No target
agent applications were executed.

## Result

All seven dedicated adversarial and control tests pass in the final focused
run. Two order-dependent false differences found during review were corrected.
The checked ownership, grouping, gate, and delegation changes remain
distinguishable. No false equivalence was observed in these seven cases.

The [receipt](independent-equivalence-review-results.json) records the input
hashes and links the combined focused run that includes these tests.
The source is in
[`tests/test_equivalence_audit.py`](../../../tests/test_equivalence_audit.py).

| Change being compared | Required result | Final observed result |
| --- | --- | --- |
| Reverse effect rows when two identical reads occupy different bond positions and one shares a callable with a write | Preserve the known projection; retain ambiguous position ownership | `unknown`, `known_structure_equal=True` |
| Reverse formula children for an unspecified heuristic read plus an exact gated read/write tool | Preserve the known projection; retain uncertainty in heuristic/gate mapping | `unknown`, `known_structure_equal=True` |
| Move read/write ownership between the directly entered agent and its delegated child | Detect the changed owning agent | `different`, `known_structure_equal=False` |
| Reverse delegation while preserving element counts | Detect the changed relationship | `different`, `known_structure_equal=False` |
| Keep two tools and the same operations, changing `[read, write] + [read]` to `[read, read] + [write]` | Detect the changed callable groups | `different`, `known_structure_equal=False` |
| Keep one gate, moving it from a read to a write | Detect the changed protected operation | `different`, `known_structure_equal=False` |
| Reverse independent formula children, tool records, and effect rows in a fully specified model | Preserve structural identity | `equivalent`, `known_structure_equal=True` |

## Defects found and corrected

The initial implementation assigned each metadata effect to the first
compatible formula coupling and then removed that coupling from the available
positions. This made the assignment depend on list order where several
positions were compatible.

The first counterexample placed one `R_t+F_s` directly under `E_s` and another
under `G_c`. One tool owned a read and a write; another owned only a read.
Reversing only the capability metadata changed the graph chosen by the
comparison. It returned `unknown`, but also `known_structure_equal=False` and
`supported_difference`. The reported difference came from the arbitrary
assignment, not from a changed structural input.

The second counterexample combined a heuristic read without a gate annotation
with an exact gated read/write tool. Reordering formula children allowed the
heuristic row to consume the exact gated read position, leaving the exact row
unmapped. Again, the input described the same structure in a different order.

The revised projection keeps owned-effect records separate from formula
positions, links all compatible positions, and checks matching feasibility.
Ambiguity stays explicit. It does not use a source ordinal as an ownership
witness. The regression controls verify that this change preserves actual
differences in grouping, gate placement, ownership, and delegation.

## Scope and limits

The comparison checks represented structure. It does not prove behavioral or
runtime equivalence. Source IDs, paths, line numbers, and arbitrary agent/tool
names are provenance, while the tested structural relationships remain in the
comparison.

Unresolved inventory, unexamined motifs, heuristic effects, and ambiguous
effect-position ownership still force an `unknown` result even when the known
projection matches. Predicate alpha-renaming and logical equivalence are not
proved by these tests. Seven focused cases establish the checked behaviors;
they do not establish complete framework coverage or general Python-program
equivalence.
