---
type: concept
title: Structural Formula AST and Notation (asm.formula)
description: The small literal AST (Leaf, Coupling, Gated, Containment, Bond, Formula) that records a composite's instantiated elements and required relationships, and the condensed notation it renders.
tags: [structural-formula, notation, ast, structural-identity]
---

# Structural Formula AST and Notation (`asm.formula`)

A **structural formula** records the elements a composite (one agent) has
instantiated from the [element inventory](elements.md) and the *required
relationships* among them — never the full generality of a graph-rewriting
system. `asm.formula` mirrors Table 2 of the paper's notation exactly, on
purpose: the AST is small and literal so that `notation()` can reproduce the
paper's condensed formulas character-for-character
(`docs/NOTATION.md`, `tests/test_formula_notation.py`).

## Node types

Every node subclasses `Node`, which defines two rendering methods
(`notation()` for how a node prints at the top level of a formula, `as_item()`
for how it prints nested inside a dot-list or containment scope) and an
`elements()` generator that yields every `Element` the node references, for
[graph construction](graph.md).

| Type | Notation | Meaning |
|---|---|---|
| `Leaf(symbol)` | `G_c` | a bare element |
| `Coupling(operation, substrate)` | `R_t+D_b` | an operation performed against a substrate |
| `Gated(child)` | `(W_t+E_x)[gated]` | a gate structurally present before `child` can execute |
| `Containment(children, scope="sandbox")` | `⟨(R_t+F_s)·(W_t+F_s)⟩_sandbox` | a scope in which one or more couplings resolve |
| `Bond(parent, children)` | `E_s-(G_c·W_m)` | a required structural relationship: `parent` is required for each of `children` |
| `Formula(root)` | — | the complete formula for one composite; `root` is usually a `Bond` rooted at `E_s` |

`Leaf` and `Coupling` validate their symbols in `__post_init__` by calling
`asm.elements.get()` — constructing either with an unknown symbol raises
`KeyError` immediately (see [Element Inventory](elements.md)).

### Rendering rules: `notation()` vs. `as_item()`

* `Coupling.as_item()` always parenthesizes: `(R_t+D_b)`, since couplings
  are typically nested inside a dot-list or containment scope.
* `Bond.notation()` has three cases: no children renders as just the
  parent; exactly one child renders as an explicit chain (`E_c-P_c`, used
  for the model-based-planning pattern's `E_c-P_c` cognition chain); more
  than one child renders as a parenthesized dot-list attached to the parent
  (`E_s-(G_c·W_m·W_s)`). `Bond.as_item()` always wraps the whole thing in
  parens, which is what lets a `Bond` itself be nested as a child of another
  `Bond` (e.g. `(E_c-P_c)` as one item in a larger dot-list, per
  `test_model_based_planning_agent`).
* `Containment.notation()` joins each child's `as_item()` with `·` inside
  `⟨...⟩_scope`.
* `Gated.notation()` appends `[gated]` to the wrapped child's notation.

### Formula-level element de-duplication

`Formula.elements()` walks the whole tree and de-duplicates by symbol while
preserving first-seen order (`seen.setdefault(el.symbol, el)`), so a formula
that couples the same operation twice (e.g. `R_t+F_s` inside a sandbox and
`R_t+E_x` outside it) still reports each *distinct element* exactly once in
`elements()` — this is what [`requirements.diff()`](../governance/requirements-and-drift.md)
compares between a declared and effective identity's symbol sets.

## Worked example (paper Figure 12, main agent)

```python
from asm.formula import Formula, Bond, Leaf, Coupling, Containment

formula = Formula(
    Bond(
        Leaf("E_s"),
        (
            Leaf("G_c"),
            Leaf("W_m"),
            Leaf("W_s"),
            Containment(
                (Coupling("R_t", "F_s"), Coupling("W_t", "F_s"), Coupling("L_t", "C_e")),
                scope="sandbox",
            ),
            Coupling("W_t", "D_b"),
            Coupling("C_t", "E_x"),
        ),
    )
)
assert formula.notation() == (
    "E_s-(G_c·W_m·W_s·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(W_t+D_b)·(C_t+E_x))"
)
```

This is the exact formula the [`DeepAgentsAdapter`](../extraction/deepagents-adapter.md)
derives for `main-agent` in the vacation-planning fixture — see that page for
how each `Coupling`/`Containment`/`Bond` piece is populated from source.

```mermaid
flowchart TB
    Es["Leaf: E_s"]
    Gc["Leaf: G_c"]
    Wm["Leaf: W_m"]
    Ws["Leaf: W_s"]
    Cont["Containment scope=sandbox"]
    RtFs["Coupling R_t+F_s"]
    WtFs["Coupling W_t+F_s"]
    LtCe["Coupling L_t+C_e"]
    WtDb["Coupling W_t+D_b"]
    CtEx["Coupling C_t+E_x"]

    Es --> Gc
    Es --> Wm
    Es --> Ws
    Es --> Cont
    Cont --> RtFs
    Cont --> WtFs
    Cont --> LtCe
    Es --> WtDb
    Es --> CtEx
```

Rendered notation: `E_s-(G_c·W_m·W_s·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(W_t+D_b)·(C_t+E_x))`

## Scope boundary: structural vs. functional identity

The formula records **that** a coupling, containment, or gate exists —
never the *meaning* of what it touches. Per Section 4 of the paper (echoed
in `README.md`'s "Boundary between structure and function" and
`docs/NOTATION.md`'s "What is *not* structural"), `asm.formula` deliberately
omits:

* the semantic sensitivity of a coupling's target (a refund ledger and a
  weather API are both just `R_t+E_x`);
* whether a `W_t` write is reversible or irreversible;
* whether an operation is terminal or propagates further downstream;
* the meaning of a particular input/output payload.

These require deployment semantics and observed outcomes, and belong to a
later *functional identity* layer the paper explicitly leaves out of scope.
`asm` follows the same boundary everywhere: nothing in this library infers
meaning from a target name beyond *substrate type* classification (file
system vs. database vs. external interface vs. code-execution environment —
see [Classification](../extraction/classification.md)). This is why a
structural formula is a stable, comparable artifact across deployments —
and why [`requirements`](../governance/requirements-and-drift.md) exists as
a *separate* layer imposing conditions on top of it, rather than baking
sensitivity/reversibility judgments into the formula itself.

## Focused tests

`tests/test_formula_notation.py` reproduces the paper's catalog of common
agent patterns (Section 5) and asserts `notation()` matches the published
formula exactly for each: retrieval-search, read/write ReAct, supervisor,
model-based-planning (exercising the `Bond`-nested-as-child case via
`E_c-P_c`), Deep Agents, and plan-and-execute (exercising `G_c-A_s`). It also
proves formula equivalence across differently-described deployments that
happen to share the same instantiated elements (`test_pii_deployment_equivalence`).

## Validation

```bash
pytest -q tests/test_formula_notation.py
```

## Related pages

* [Element Inventory](elements.md) — the symbol vocabulary every `Leaf`/`Coupling` validates against.
* [Boundary and Identity](boundary-and-identity.md) — how a `Formula` attaches to a `Composite` alongside input boundaries.
* [Graph Representation](graph.md) — how a formula's tree is walked into a `networkx` graph.
