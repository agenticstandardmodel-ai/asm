---
type: concept
title: Governance Requirements and Declared-vs-Effective Drift (asm.requirements)
description: How NoCoupling, Contained, and Gate requirements are evaluated against a derived structural identity, and how requirements.diff() detects structural drift between a declared and an effective identity.
tags: [governance, requirements, drift, structural-identity]
---

# Governance Requirements and Drift (`asm.requirements`)

`asm.requirements` is deliberately a **separate layer** from
[`asm.formula`](../core-model/formula.md): "the formula describes the
architecture that is present, while the requirement describes a condition
imposed on that architecture" (Section 5.6 / Section 6 of the paper, quoted
in the module docstring). This module has two independent jobs: evaluating
governance requirements against one derived
[`StructuralIdentity`](../core-model/boundary-and-identity.md), and comparing
two identities (declared vs. effective) to detect **structural drift**.

## Requirements: `Requirement` and `RequirementResult`

```python
class Requirement:
    name: str = "requirement"
    def evaluate(self, composite: Composite) -> RequirementResult: ...
```

`evaluate_all(identity, requirements)` runs every requirement against every
composite in an identity and returns a flat `list[RequirementResult]`
(one per composite × requirement pair). `RequirementResult` carries
`requirement`, `composite`, `satisfied: bool`, and a `detail` string;
`__str__` renders `[PASS]`/`[FAIL] <composite>: <requirement> — <detail>`.

### `NoCoupling(operation, substrate=None)`

Fails if any `Coupling` in the composite's formula uses `operation`
(optionally restricted to a specific `substrate`) — walks the formula tree
recursively through `Gated`, `Containment`, and `Bond` nodes to find every
offending coupling and lists them in `detail`. Example:
`NoCoupling(operation="W_t")` fails a composite that has any write coupling
anywhere, contained or not, gated or not.

### `Gate(operation, substrate=None)`

Fails if any matching `Coupling` is **not** wrapped in a `Gated` node —
tracks a `gated` flag while walking so a `Coupling` nested inside a `Gated`
parent is recognized as satisfying the requirement, and lists every ungated
offender.

**Known limitation, verified by direct execution:** the `gated` flag is
only threaded through `Gate.evaluate`'s own recursive calls for `Gated` and
`Bond` nodes — the `Containment` branch (`for c in node.children: walk(c)`)
calls `walk(c)` without forwarding `gated`. So for a hypothetical
`Gated(Containment((Coupling("L_t", "C_e"),), scope="sandbox"))` — a gate
wrapping an entire containment scope rather than a single coupling —
`Gate(operation="L_t").evaluate(...)` incorrectly reports the coupling as
**ungated** (`[FAIL] agent: L_t gated — ungated: L_t+C_e`), even though it
is structurally gated. This shape does not currently arise from either
shipped adapter (both only wrap a bare `Coupling` in `Gated`, never a
`Containment`), so no existing test exercises it — but a new adapter that
gates an entire containment scope rather than an individual coupling would
hit this gap. The [graph-based `Contained` requirement](#containedoperation-scopenone)
<!-- openwiki: broken internal link [../core-model/graph.md#_walk-formula-tree-graph-nodesedges] heading anchor "_walk-formula-tree-graph-nodesedges" does not exist in "../core-model/graph.md". Fix the href or restore the target, then delete this comment. -->
below does not have this problem, since [`StructuralGraph._walk`](../core-model/graph.md#_walk-formula-tree-graph-nodesedges)
sets `gated=True` on the containment's returned node id regardless of
nesting.

### `Contained(operation, scope=None)`

The one requirement implemented in terms of the [graph
representation](../core-model/graph.md) rather than walking the formula
directly: it builds a throwaway `StructuralIdentity(kind="check")` holding
just the one composite, converts it to a `StructuralGraph`, and checks every
`coupling`-kind node whose `symbol == operation` for a `contained_in`
attribute (optionally matching a specific `scope`). This is how e.g. "code
execution must be sandboxed" (`Contained(operation="L_t", scope="sandbox")`)
is expressed and validated.

## Declared vs. effective diff: `diff()` and `DriftReport`

```python
def diff(declared: StructuralIdentity, effective: StructuralIdentity) -> list[DriftReport]:
```

For every composite name present in *either* identity, `diff()` builds a
`DriftReport` comparing the declared and effective element sets
(`{el.symbol for el in formula.elements()}` — see [`Formula.elements()`
de-duplication](../core-model/formula.md#formula-level-element-de-duplication)):

* `added_elements` — symbols present in effective but not declared (the
  capability drift a harness introduces that a tool-list-only review would
  miss).
* `removed_elements` — symbols present in declared but not effective (rare,
  but structurally meaningful — e.g. a declared tool the resolved deployment
  never actually wires up).
* `declared_formula` / `effective_formula` — the full rendered notation for
  each side, `"(absent)"` if that composite doesn't exist on that side at
  all.
* `drifted` (property) — `True` if there are any added/removed elements *or*
  the rendered notations differ even with the same element set (e.g. a gate
  added without a new element).

`DriftReport.__str__` renders the exact multi-line format `asm diff` prints
(see [CLI](../cli.md)):

```
flights-agent: DRIFT DETECTED
  + added:   C_e, F_s, L_t
  declared:  E_s-(G_c·W_m·(R_t+E_x)·(W_t+E_x))
  effective: E_s-(G_c·W_m·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(R_t+E_x)·(W_t+E_x)[gated])
```

```mermaid
sequenceDiagram
    participant CLI as asm diff
    participant Extract as asm.extraction
    participant Diff as requirements.diff()
    CLI->>Extract: extract_declared(source)
    Extract-->>CLI: declared StructuralIdentity
    CLI->>Extract: extract(source)
    Extract-->>CLI: effective StructuralIdentity
    CLI->>Diff: diff(declared, effective)
    loop each composite name in either identity
        Diff->>Diff: build DriftReport (added/removed elements, notations)
    end
    Diff-->>CLI: list[DriftReport]
    CLI->>CLI: print each report; exit 2 if any drifted and --fail-on-drift
```

This is the same mechanism [`DeepAgentsAdapter`](../extraction/deepagents-adapter.md)
demonstrates end-to-end for the vacation-planning fixture: comparing
`extract_declared(fixture)` against `extract(fixture)` surfaces exactly the
harness-supplied capabilities (`W_s`, `F_s`, `C_e`, the sandbox containment,
the `interrupt_on` gates) that a review limited to the declared tool list
would never see (Section 6.4).

## Focused tests

* `tests/test_requirements.py` — unit tests for each requirement type in
  isolation, hand-built with `Formula`/`Bond`/`Coupling`/`Gated`: a
  `NoCoupling(operation="W_t")` passing on a declared identity and failing
  on an effective one with an added write coupling; `Gate` passing/failing
  on gated/ungated formulas; `Contained` passing/failing on
  contained/uncontained formulas; and `test_diff_detects_added_elements`
  confirming `diff()` reports the right added elements and `drifted=True`.
* `tests/test_vacation_extraction.py::test_drift_report_flags_every_composite`
  — the end-to-end version: every composite in the vacation-planning fixture
  drifts between declared and effective, exercising `diff()` against real
  extraction output rather than hand-built formulas.

## Validation

```bash
pytest -q tests/test_requirements.py
pytest -q tests/test_vacation_extraction.py -k drift
```

## Related pages

* [Structural Formula](../core-model/formula.md) — the tree `NoCoupling`/`Gate` walk directly.
* [Graph Representation](../core-model/graph.md) — what `Contained` builds and queries.
* [CLI](../cli.md) — `asm diff`, the user-facing entry point to `diff()`.
* [DeepAgents Adapter](../extraction/deepagents-adapter.md) — the adapter whose declared/effective outputs the vacation-planning drift test compares.
