# Structural Formula Notation

The library implements the following notation from Table 2 of the paper.

| Notation | Meaning | `asm` type |
|---|---|---|
| `X-Y` | a required structural relationship between X and Y | `Bond(parent, (child,))` |
| `X-(Y·Z)` | Y and Z each attach directly to the same parent X | `Bond(parent, (child1, child2, ...))` |
| `X+Y` | operation X performed against substrate Y, e.g. `R_t+D_b` | `Coupling(operation, substrate)` |
| `⟨...⟩_scope` | a containment scope in which one or more couplings resolve | `Containment(children, scope)` |
| `[gated]` | a gate is structurally present before the annotated operation can execute | `Gated(child)` |
| `I_k→X` | an input boundary through which information or control can enter X | `InputBoundary(target, source)` |
| `A_i --A_2--> A_j` | delegation from agent composite A_i to agent composite A_j | `Delegation(source, target)` |

## Worked example

The library derives this compact formula for the vacation-planning main agent in Section 6:

```
E_s-(G_c·W_m·W_s·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(W_t+D_b)·(C_t+E_x))
```

built with:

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

## What is *not* structural

Per Section 4, structural identity intentionally omits:

* the semantic meaning of a particular input/output (payload content),
* whether a write is reversible or irreversible,
* whether an operation is terminal or propagates downstream,
* target sensitivity (a refund ledger vs. a weather API are both `R_t`).

These require deployment semantics and observed outcomes — a later
*functional identity* layer the paper explicitly leaves out of scope.
`asm` follows the same boundary: nothing in this library infers meaning
from a target name beyond substrate *type* classification (file system vs.
database vs. external interface vs. code-execution environment).
