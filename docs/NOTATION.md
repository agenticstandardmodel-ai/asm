# Structural Formula Notation

The library implements the following parts of Table 2 and Section 4 of the
paper. The [conformance matrix](THEORY_CONFORMANCE.md) records remaining
notation and derivation gaps. Representation of a structural claim and
evidence establishing that claim are separate questions.

| Notation | Meaning | `asm` type |
|---|---|---|
| `X-Y` | a required structural relationship between X and Y | `Bond(parent, (child,))` |
| `X-(Y·Z)` | Y and Z each attach directly to the same parent X | `Bond(parent, (child1, child2, ...))` |
| `X+Y` | operation X performed against substrate Y, e.g. `R_t+D_b` | `Coupling(operation, substrate)` |
| `⟨...⟩_scope` | a containment scope in which one or more couplings resolve | `Containment(children, scope)` |
| `[gated]` | a gate is structurally present before the annotated operation can execute | `Gated(child)` |
| `[terminal, gated, reversible]` | explicitly assessed motifs of one coupling; omitted dimensions remain unexamined | `Motifs(Coupling(...), propagation=..., gating=..., reversibility=...)` |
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

## Coupling motifs

Section 4 treats these distinctions as **structural motifs**. Earlier versions
of this guide incorrectly excluded propagation and reversibility from structural
identity. The manuscript has not been changed to match that implementation gap.

| Dimension | Values | Scope |
| --- | --- | --- |
| `propagation` | `terminal`, `propagating` | Whether the resolved construction exposes a downstream consumer, with the manuscript's additional persistent-write default |
| `gating` | `gated`, `ungated` | Whether a gate stands between the operation and its effect within the assessed scope |
| `reversibility` | `reversible`, `irreversible` | Write couplings only: whether a restoration operation is reachable within the resolved construction |

```python
from asm import Coupling, Motifs

write = Motifs(
    Coupling("W_t", "F_s"),
    propagation="propagating",
    gating="gated",
    reversibility="reversible",
)
assert write.as_item() == "(W_t+F_s)[propagating, gated, reversible]"
```

This example supplies the annotations explicitly. It does not demonstrate that
an extractor discovered a consumer, verified approval enforcement, or recovered
a restoration path. `Motifs` rejects reversibility annotations on `R_t`, `L_t`
and `C_t`; the manuscript defines that dimension only for `W_t`.

An omitted value is `None`, not the other member of a dichotomy. A bare
`W_t+F_s` does not assert terminal, ungated or irreversible. The notation omits
unexamined tags, while the graph's JSON export retains each dimension in a
nullable `motifs` mapping. For non-write operations, a null `reversibility` is
inapplicable; for a write it is unexamined. The existing graph `gated` boolean
remains a positive-annotation compatibility flag: `False` alone does not prove
the absence of a gate. Use `motifs.gating` to distinguish an explicit `ungated`
annotation from an unexamined value.

`Gated(Coupling(...))` remains supported and retains its existing notation. Its
graph projection records `motifs.gating="gated"`. Requirement checks traverse
both forms. A `Gate` requirement fails closed when a matching coupling's gate
has not been examined, with `incomplete=True` and a separate explanation; it
does not relabel that unknown as an observed ungated operation.

The source extractor does not automatically assign propagation or reversibility.
In particular, `F_s` alone does not establish that storage persists independently
of an execution. The manuscript's persistent-write default needs an explicit
persistence and scope witness, distinct from a witness for an observed downstream
consumer. A missing restoration operation in a partial inventory cannot establish
irreversibility. See the [evidence rules and open questions](THEORY_CONFORMANCE.md#motif-evidence-rules)
before adding any automatic motif inference.

## Boundary of the structural claim

Payload meaning, target sensitivity, authority and observed consequences remain
outside this structural account. A structurally represented gate does not show
that it was enforced in a run, and a represented reversal path does not show that
it was used successfully. The later functional layer addresses consequences and
deployment-specific interpretation; it does not absorb the structural motifs
already defined in Section 4.
