---
type: concept
title: Element Inventory (asm.elements)
description: The 20-element candidate inventory that every structural formula and graph is built from, organized by dependency-depth period and architectural-role group.
tags: [element-inventory, structural-identity, data-model]
---

# Element Inventory (`asm.elements`)

`asm.elements` defines the fixed, closed vocabulary that every other part of
the library builds on: twenty **elements**, each a recurring architectural
function ("a role that remains meaningful when the implementation used to
realize it changes — not a specific piece of code, product, or proprietary
feature," per the module docstring). Nothing downstream — [structural
formulas](formula.md), the [graph representation](graph.md), [extraction
adapters](../extraction/overview.md), [governance
requirements](../governance/requirements-and-drift.md) — introduces a
symbol that isn't one of these twenty.

Reproduced from Table 1 of the paper *A Periodic Table for Agentic Systems:
Structural Identity as a Foundation for Functional Prediction* (Hinton,
2026); the canonical human-readable table lives in
[`docs/ELEMENTS.md`](/docs/ELEMENTS.md).

## The `Element` type and two organizing axes

```python
@dataclass(frozen=True)
class Element:
    symbol: str   # e.g. "E_s"
    name: str
    period: Period
    group: Group
```

Every element is classified along two independent axes:

* **`Period`** (`P1`–`P4`) — typical *dependency depth*: `P1 Substrate-realized`
  (infrastructure that exists independent of any particular execution),
  `P2 Substrate-coupled` (an operation or state tied directly to a
  substrate), `P3 Execution-scoped` (state/memory/cognition that exists only
  within a running composite), `P4 Composite-dependent` (elements — like
  predictive cognition or action selection — that only make sense in terms
  of other composite behavior). Period is descriptive, not an enforced
  dependency rule.
* **`Group`** (`Enum`) — architectural role: `INFRASTRUCTURE`, `OPERATION`,
  `STATE`, `RETENTION`, `COGNITION`, `DIRECTION`.

## The twenty elements

| Symbol | Name | Period | Group |
|---|---|---|---|
| `C_e` | Code Execution Environment | P1 | Infrastructure |
| `F_s` | File System Environment | P1 | Infrastructure |
| `D_b` | Structured Data Store | P1 | Infrastructure |
| `E_x` | External System Interface | P1 | Infrastructure |
| `R_t` | Read Operation | P2 | Operation |
| `W_t` | Write Operation | P2 | Operation |
| `L_t` | Transform Operation | P2 | Operation |
| `C_t` | Communicate Operation | P2 | Operation |
| `E_s` | Execution State | P2 | State |
| `W_s` | Workflow State | P3 | State |
| `C_p` | Checkpoint State | P3 | State |
| `S_s` | Session Memory | P3 | Retention |
| `W_m` | Working Memory | P3 | Retention |
| `E_m` | Episodic Memory | P3 | Retention |
| `S_m` | Semantic Memory | P4 | Retention |
| `P_m` | Procedural Memory | P4 | Retention |
| `G_c` | Generative Cognition | P3 | Cognition |
| `E_c` | Encoding Cognition | P3 | Cognition |
| `P_c` | Predictive Cognition | P4 | Cognition |
| `A_s` | Action Selection | P4 | Direction |

`ELEMENTS: dict[str, Element]` maps every symbol to its `Element`, and
`get(symbol)` looks one up, raising `KeyError` for an unrecognized symbol
(`asm/elements.py`; `tests/test_elements.py::test_unknown_symbol_raises`).
Every [`Leaf`](formula.md#node-types) and [`Coupling`](formula.md#node-types)
constructed by `asm.formula` calls `get_element()` in `__post_init__`, so an
invalid symbol fails immediately at formula-construction time rather than
silently propagating into notation or a graph.

## Operation semantics (why classification is hard)

The four **Operation**-group elements — `R_t`, `W_t`, `L_t`, `C_t` — are
classified by *the architectural effect the resolved construction makes
reachable*, not by the transport or OS primitive used to implement it
(`docs/ELEMENTS.md` "Operation semantics"):

* **`R_t` (Read)** — obtains information without intentionally changing the
  domain state a substrate represents.
* **`W_t` (Write)** — intentionally creates, updates, or deletes represented
  state.
* **`L_t` (Transform)** — changes the representation/content available to
  the process without requiring mutation of a target substrate.
* **`C_t` (Communicate)** — transmits information outside the executing
  composite, even when the transport persists bytes as part of delivery.

This distinction is exactly what the [classification
subsystem](../extraction/classification.md) has to infer heuristically from
a tool's name, since extraction never executes the tool body.

## Why "named skills" aren't elements

A reusable skill (a "transformation skill," "information skill," etc.) can
generally be decomposed into a composition of cognition, state, action
selection, and one or more operations against a substrate. `asm` deliberately
does not model skills as a first-class type — doing so would mix primitive
architectural functions with reusable compositions of them. Extractors
decompose skills into these twenty elements instead (`docs/ELEMENTS.md`).

## Focused tests

`tests/test_elements.py` pins the inventory's shape as a contract other
modules rely on:

* `test_twenty_elements` — `len(ELEMENTS) == 20`, catching accidental
  additions/removals.
* `test_lookup` — `get()` returns the right `name`/`group`/`period` for
  spot-checked symbols.
* `test_unknown_symbol_raises` — `get("Z_z")` raises `KeyError`, the
  invariant `Leaf`/`Coupling` rely on to fail fast on a bad symbol.
* `test_groups_present` — every `Group` enum member has at least one
  element, so the group taxonomy stays exhaustive.

## Validation

```bash
pytest -q tests/test_elements.py
```
