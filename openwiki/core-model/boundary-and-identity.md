---
type: concept
title: Boundary and Identity (asm.boundary, asm.identity)
description: How input boundaries and inter-agent delegation are represented, and how a Composite (one agent) and StructuralIdentity (a full resolved deployment closure) tie a formula and its boundaries together.
tags: [structural-identity, boundary, composite, delegation]
---

# Boundary and Identity (`asm.boundary`, `asm.identity`)

While [`asm.formula`](formula.md) describes what a composite *contains*,
`asm.boundary` describes *where information or control can enter or leave*
that composition — without assigning semantic meaning to what crosses.
`asm.identity` is the layer that ties a composite's formula and its boundary
surfaces together into one agent's identity, and aggregates one or more
composites plus their delegation relationships into a full **resolved
deployment closure**.

## `asm.boundary`: crossing points

Two frozen dataclasses, each with a `notation()`/`__str__`:

* **`InputBoundary(target="E_s", source="ext")`** — a direct-invocation
  input boundary, rendered `I_k→X` (e.g. `I_ext→E_s`). `target` is the
  element/composite reached (usually `E_s`, the composite's execution
  state); `source` is used only when the interface class is resolvable from
  the construction, defaulting to `"ext"` for a generic external
  invocation.
* **`Delegation(source, target)`** — delegation from one agent composite to
  another, rendered `A_i─A_2→A_j`. The paper's convention (Section 3.6,
  reflected in the docstring) is that the result returned through a
  delegated call is treated as part of this relationship unless the source
  composite exposes an additional communication surface of its own.

## `asm.identity`: `Composite` and `StructuralIdentity`

```python
@dataclass
class Composite:
    name: str
    formula: Formula
    input_boundaries: list[InputBoundary] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)
```

A `Composite` is the structural identity of a *single* agent: a name, its
[`Formula`](formula.md), zero or more `InputBoundary` entries, and free-form
`metadata` (extraction adapters stash things like `{"framework":
"deepagents", "role": "main"}` and the `review` list of low-confidence
classifications here — see [Classification](../extraction/classification.md)).
`Composite.notation()` delegates to `self.formula.notation()`; `to_dict()`
serializes name/formula-notation/sorted element symbols/input-boundary
notations/metadata for the CLI's `--format json` output.

```python
@dataclass
class StructuralIdentity:
    composites: dict[str, Composite] = field(default_factory=dict)
    delegations: list[Delegation] = field(default_factory=list)
    kind: str = "effective"  # "declared" | "effective"
    source: Optional[str] = None
```

A `StructuralIdentity` is the full resolved deployment closure: one or more
`Composite`s plus the `Delegation` relationships between them.
`add(composite)` and `delegate(source, target)` build it up; `__getitem__`,
`__iter__`, `__len__` make it dict-and-iterable-like over its composites.

### `kind`: declared vs. effective

`kind` is the field that makes the whole declared-vs-effective drift check
possible (Section 1, Section 5.6 of the paper):

* **`"declared"`** — the architecture recoverable from *only* what a
  developer explicitly wrote (tool lists, direct couplings) — no harness
  defaults, no implicitly-granted gates or containment.
* **`"effective"`** — the architecture derived from the *resolved
  construction* (harness, middleware, backend, permissions together) —
  what's actually reachable in the deployed closure.

[`asm.extraction`](../extraction/overview.md)'s `extract()` and
`extract_declared()` produce `StructuralIdentity` objects with `kind` set to
`"effective"` and `"declared"` respectively; [`asm.requirements.diff()`](../governance/requirements-and-drift.md)
compares a pair of them composite-by-composite.

### `root_composites()`

Returns composites that are **not** the target of any delegation — i.e. the
entry points reachable directly from outside the deployment (as opposed to
sub-agents only reachable via an `A_2` delegation edge). Computed as
`{d.target for d in self.delegations}` subtracted from all composite names.

### `summary()` / `__str__`

Produces the human-readable multi-line text the CLI prints for `asm extract
--format text` (the default): one line per composite (`name: notation()`),
each composite's input boundaries indented beneath it, then each delegation
line — this is exactly what `StructuralIdentity.summary()` builds and what
`asm.cli._cmd_extract` prints unmodified.

## Worked example: the vacation-planning deployment closure

The `DeepAgentsAdapter` (see [DeepAgents Adapter](../extraction/deepagents-adapter.md))
produces a `StructuralIdentity` with three composites and two delegation
edges from `tests/fixtures/vacation_agent.py`:

```mermaid
flowchart LR
    ext(["I_ext"]) -.-> main["main-agent (root)"]
    main -. A_2 .-> flights["flights-agent"]
    main -. A_2 .-> hotel["hotel-agent"]
```

* `main-agent` is the only composite with an `InputBoundary` (`I_ext→E_s`)
  and the only `root_composites()` entry — `flights-agent` and
  `hotel-agent` are each a delegation target and have no input boundaries of
  their own (`tests/test_vacation_extraction.py::test_main_agent_has_input_boundary`,
  `test_subagents_have_no_direct_input_boundary`).
* `identity.delegations == [Delegation("main-agent", "flights-agent"),
  Delegation("main-agent", "hotel-agent")]`
  (`test_delegation_edges`).
* The *declared* identity for the same fixture has `delegations == []`
  entirely (`test_no_delegation_in_declared_identity`) — `subagents=` is
  harness configuration, invisible to a derivation restricted to explicit
  tool declarations.

## Focused tests

* `tests/test_vacation_extraction.py` — end-to-end assertions on composite
  names, input boundaries, and delegation edges for a real multi-composite
  deployment (see also [DeepAgents Adapter](../extraction/deepagents-adapter.md)).
* `tests/test_graph.py::test_multiple_composites_and_delegation` — confirms
  a delegation edge in the [graph representation](graph.md) connects the
  correct root nodes of two composites.

## Validation

```bash
pytest -q tests/test_vacation_extraction.py -k "delegation or boundary"
```

## Related pages

* [Structural Formula](formula.md) — what a `Composite.formula` contains.
* [Graph Representation](graph.md) — how boundaries/delegations become graph edges.
* [DeepAgents Adapter](../extraction/deepagents-adapter.md) — the adapter that populates delegation and input boundaries for Deep Agents constructions.
