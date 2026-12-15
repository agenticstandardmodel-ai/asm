# Manuscript, notation and derivation conformance

This matrix compares the implementation with Andrew Hinton's *A Periodic Table
for Agentic Systems: Structural Identity as a Foundation for Functional
Prediction*, Sections 3 and 4. The normative text consulted was
`agentic_structural_identity_revised_1.tex`, saved revision 1, modified December
6, 2026, and reviewed December 14, 2026. The manuscript was not rewritten to
match implementation shortcuts. The [paper page](https://agenticstandardmodel.ai/paper/)
is the public entry point.

Representation, automatic derivation and runtime validation are different
claims. Every inventory symbol is representable, but that does not mean every
symbol can be recovered automatically from arbitrary source. A formula assembled
by a test author establishes notation support; it does not establish extraction
accuracy. The [milestone evaluation](AGENT_FORMULA_MILESTONE.md) separately
records what the extractor recovered from pinned sources.

## Conformance decisions

| Question | Decision | Implementation consequence |
| --- | --- | --- |
| What is the analysis unit? | The underlying agent and capability-contributing harness scope | Whole-application closure is not a prerequisite for a partial agent formula |
| Are propagation and reversibility structural? | Yes. Section 4 explicitly includes them | `Motifs` represents them; the earlier exclusion in `NOTATION.md`, `LIMITATIONS.md` and the README is corrected |
| What does an omitted motif mean? | Unexamined, with reversal inapplicable to non-writes | No implicit terminal, ungated or irreversible annotation; nullable graph fields retain the distinction |
| Does a configured approval policy establish enforcement? | No | `Gated` records the represented gate; source evidence and runtime observations remain separate |
| Is a callable limited to one effect? | No | Multiple couplings may belong to one owned tool; coupling count is not callable count |
| Is every Python statement an element? | No | Internal updates realizing working/workflow state do not become external write couplings |
| Does a source location identify architecture across refactoring? | No | [Exact structural comparison](STRUCTURAL_EQUIVALENCE.md) excludes incidental provenance and qualifies unknowns |
| Is twenty a fixed count? | No. Section 3 calls the inventory provisional | No element is added for a parser gap or a product/framework name |

## Element inventory

All twenty symbols and their period/group placements agree with the consulted
manuscript. `Leaf` represents a standalone element; `Coupling` joins an operation
to a substrate. The source-analysis column is deliberately narrower than
representation support.

Validation references below are **E** = [inventory tests](../tests/test_elements.py),
**F** = [formula projection tests](../tests/test_formula_notation.py),
**G** = [graph tests](../tests/test_graph.py), and **A** =
[agent-definition tests](../tests/test_agent_definitions.py). These tests check
the named supported behavior, not empirical adequacy of the inventory.

| Symbol and role | Representation and source evidence | Unknowns and limits | Validation |
| --- | --- | --- | --- |
| `C_e`, code execution environment | Substrate of an execution coupling; legacy sandbox adapter adds a modeled execution environment | A sandbox-like name is not isolation proof; version/profile-dependent exposure requires its own contract | E, F, G |
| `F_s`, filesystem environment | Substrate of independently supported filesystem effects; exact `Path` receivers provide bounded source evidence | A filesystem type does not establish persistence, sharing, permissions or every operation of an unresolved tool | E, F, G, A |
| `D_b`, structured data store | Coupling substrate; legacy name-based classifications and explicitly authored models | Arbitrary service calls need operation/substrate evidence; a store-like identifier is not an exact effect proof | E, F |
| `E_x`, external interface | Coupling substrate; standard agent response convention and classified external capabilities | A response convention is not a measured send, and an unresolved target cannot establish a particular external service | E, F, A |
| `R_t`, read operation | One coupling per supported information-acquisition effect, with its owner and witness | Internal value manipulation is not an external read; an incomplete inventory cannot prove read-only behavior | E, F, G, A |
| `W_t`, write operation | One coupling per supported external state-changing effect | A function name is heuristic; multiple effects and their conditions must be retained independently | E, F, G, A |
| `L_t`, transform operation | Coupling or explicit model; legacy transform classification and execution conventions | Do not expand every internal arithmetic/formatting statement into an architectural capability | E, F |
| `C_t`, communicate operation | Coupling, including the parent response convention | An internal function return or delegated child return does not independently establish another external communication surface | E, F, A |
| `E_s`, execution state | Root of a recognized agent composite | A workflow node or a class named `Agent` is not sufficient evidence of a cognitive agent boundary | E, F, G, A |
| `W_s`, workflow state | `Leaf`; legacy Deep Agents workflow convention and explicitly modeled graph state | A graph's state and a model's working memory require distinct evidence; arbitrary default harness state is not inferred | E, F, G |
| `C_p`, checkpoint state | `Leaf` is available | A checkpointer argument is retained as configuration information; persistence and restoration semantics are not generally derived | E |
| `S_s`, session memory | `Leaf` is available | Session boundaries, lifetime and ownership are not inferred from a variable named `memory` | E |
| `W_m`, working memory | `Leaf` in the supported agent-core convention | The convention does not establish session or cross-session persistence | E, F, A |
| `E_m`, episodic memory | `Leaf` is available | General episode retention and retrieval are not independently recognized by the agent extractor | E |
| `G_c`, generative cognition | `Leaf` from an import-verified construction contract or an explicitly supported native cognition contract | A utility model call or ordinary graph action is not automatically an autonomous agent | E, F, A |
| `E_c`, encoding cognition | `Leaf`, including an authored `E_c-P_c` relationship | No general source recognizer distinguishes an encoding core from arbitrary preprocessing | E, F |
| `P_c`, predictive cognition | `Leaf` bonded to the represented encoding element in the catalog projection | Prediction purpose cannot be inferred solely from a function or model name | E, F |
| `S_m`, semantic memory | `Leaf` is available | Cross-session semantic retention needs an explicit memory contract and evidence | E |
| `P_m`, procedural memory | `Leaf` is available | A reusable skill name alone does not demonstrate retained procedural memory | E |
| `A_s`, action selection | `Leaf` and an authored `G_c-A_s` bond | Routing syntax alone does not establish cognition-dependent action selection | E, F |

“Available” means representable in the existing AST and graph, not automatically
recovered or empirically validated. These gaps do not establish missing elements.

## Relations, boundaries and constraints

| Manuscript construct | Implementation | Evidence and uncertainty | Validation/status |
| --- | --- | --- | --- |
| Required bond `X-Y` | `Bond(parent, children)` | Each drawn edge must correspond to the represented dependency; an attractive layout is not evidence | Formula and graph tests |
| Parallel composition `X·Y` | Children of a shared `Bond` or `Containment` | Siblings remain attached to their common parent; independent declaration ordering is not an architectural dependency | Formula and graph tests |
| Operation/substrate `X+Y` | `Coupling(operation, substrate)` | Both the architectural operation and substrate need evidence; heuristic inference must remain labeled | Formula, graph and source tests |
| Isolated scope `⟨…⟩_scope` | `Containment` | An explicitly modeled scope is representable; source naming does not certify isolation or access controls | Multi-member containment graph regression |
| Ingress `I_g` | Existing `InputBoundary` serializes `I_ext→E_s` or a supplied source label | Equivalent ingress concept, different displayed spelling; it is not a new element | Graph boundary tests; literal manuscript spelling remains a documented gap |
| Bracketed protocol surfaces such as `M_c` | Some tool exposure and ingress/delegation information is retained outside the formula | There is no general typed protocol-surface AST or complete bracketed protocol rendering | Partial support; no claim of full protocol notation conformance |
| Delegation `A_i → A_j` through `A_2` | `Delegation` and graph edges between owned composites | A child specification establishes a configured relationship; it does not prove a runtime delegation occurred | Agent child-ownership and graph delegation tests |
| Governance constraints `{…}` | Separate `Requirement` objects evaluated against an identity | A requirement is not an extracted capability. Incomplete source coverage cannot establish absence outside the analyzed portion | Requirement and incomplete-analysis tests; curly-brace formula rendering is not implemented |
| Load-bearing doubled bond `X^=` | No explicit AST representation | Ordinary `Bond` must not be reported as implementing the stronger annotation | Open notation gap; catalog tests cover only their stated core projection |

The new motif representation repairs one concrete gap. It does not close the
general protocol and doubled-bond gaps or prove all promised derivation properties.
Legacy `extract`, `diff` and snapshot contracts remain distinct from the new
agent-definition analysis.

## Motif evidence rules

`Motifs` records one coupling's assessed dimensions. It accepts only the
manuscript's named values and rejects reversibility on non-write operations.
The representation, graph JSON, DOT/Mermaid labels, and requirement traversal are
covered together in [motif semantics tests](../tests/test_motif_semantics.py).
No automatic propagation or reversibility inference is added in this milestone.

| Motif value | Evidence required before deriving it | Insufficient evidence | Current behavior |
| --- | --- | --- | --- |
| `propagating` through a consumer | A source-supported dependency from this effect's result/state to another coupling, decision or agent in the declared construction scope | Nearby code, a consumer elsewhere in the repository, or speculation about an external watcher | Explicit representation only |
| `propagating` by persistent-write default | Independent persistence of the write target plus applicability of the manuscript's default within a stated scope; record that basis separately from a downstream-consumer witness | `W_t+F_s` or `W_t+D_b` alone, without the persistence/scope contract | Explicit representation only; no blanket default |
| `terminal` | Evidence that the assessed construction has no further consumer, including an explicit closing-action justification when overriding the write default | Failure to resolve a consumer, no consumer found in a partial scan, or no consumer observed in one run | Explicit representation only |
| `gated` | A supported gate whose configuration/path covers this operation and owner | A gate with the same public name belonging to a different agent; a declared gate treated as proof of enforcement | Supported configured gates remain positive structural annotations |
| `ungated` | Complete gate coverage for the assessed operation/path, with no intervening applicable gate | An omitted motif, an unresolved policy/middleware, or a missing gate in incomplete source | Explicit `Motifs(..., gating="ungated")`; omission remains unexamined |
| `reversible` | A reachable restoration operation with identified state scope and conditions | A function named `undo`, deletion of a new object when prior state was overwritten, or a recovery procedure outside the modeled construction | Explicit representation only |
| `irreversible` | Sufficiently closed restoration scope and a documented interpretation of the manuscript's reachability/cost criterion | No restoration tool found in an incomplete inventory | Explicit representation only |

Source witnesses must remain attached to their owning agent, callable/effect and
configuration alternative. Two effects on one tool do not establish two model-
selectable actions. A guard such as `if path.exists()` is an effect condition;
it is not automatically a credential, policy or approval gate.

The manuscript's motifs describe structural arrangements. Invocation events,
approval decisions, attempted calls and observed substrate changes need separate
evidence. An observed effect does not retroactively make every source reference
resolved, and a configured effect does not prove an invocation.

### Unresolved research questions

| Question | Required resolution before general automatic derivation |
| --- | --- |
| What state must reversal restore? | Define the restoration target, prior-state scope, and observable equality criterion |
| Does compensation qualify as reversal? | Preserve the manuscript's refund example while distinguishing compensation from exact restoration; document the chosen proxy rather than silently changing its meaning |
| What if restoration is conditional? | Record the reversal path's preconditions and ownership; a conditional path cannot imply unconditional restoration availability |
| What counts as disproportionate reversal cost? | Operationalize the manuscript's criterion or leave the value unexamined; the AST must not invent a numeric threshold |
| What establishes a downstream consumer? | Specify source data/control dependencies, construction boundaries, and what completeness is necessary for a negative claim |
| What supports the persistent-write default? | Distinguish a persistence contract from observed consumption and from mere storage substrate type |
| How do profiles or permissions change a motif? | Bind the claim to the inspected framework/profile/configuration and preserve unresolved alternatives |

These questions concern derivation rules and evidence scope. They do not justify
moving Section 4's motifs out of structural identity.

## Inventory revision rule

The inventory remains provisional. A proposal for a new element must include a
documented, recurring architectural function and at least one concrete source
counterexample that the existing elements, relationships, protocols and motifs
cannot express at ASM's chosen level of abstraction. First attempt an independent
manual representation. Explain why a relation, qualifier, scope distinction or
split of an existing element would not express the missing function.

Unresolved closures, dynamic tool lists and unsupported constructors are
derivation gaps unless this manual representation fails. Conversely, reducing
everything to generic computation is not an acceptable way to protect the
inventory: it would abandon the architectural granularity the manuscript chose.
No validated twenty-first element is introduced by this work.
