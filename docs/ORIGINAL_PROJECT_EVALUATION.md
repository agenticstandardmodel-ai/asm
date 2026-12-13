# Original-project retest and theoretical fidelity

## Decision

The 0.3.0rc2 candidate preserves ASM's theoretical vocabulary and now connects
application snapshots to its existing formula, boundary, and drawing model.
It also makes measurable progress on the two original development projects,
InternAgent and kagent. **Neither project has complete application coverage.**
The reports do not certify either deployment or claim universal support for
Python applications in the LangChain family.

This evaluation addresses a gap in the original release evidence. The first
candidate was exercised on controlled fixtures and a separate held-out public
application. That did not establish that its new snapshot path worked on the
two public projects that motivated the work. We froze a direct rc1 retest before
changing the adapter, then evaluated rc2 against the same source claims.

The later rc3 routing correction preserves these original-project claim counts,
formulas and graph relationships. Its separate regression reports are
[InternAgent rc3](validation/original-projects-rc3/internagent/summary.json) and
[kagent rc3](validation/original-projects-rc3/kagent/result.json). Native action
return-routing gaps are now explicit. See the
[expanded public-application evaluation](POPULAR_PROJECT_EVALUATION.md) for the
newly discovered defect, its correction and current merge limits.

## Theory remains the representation contract

The original element inventory, formula AST, `Composite`, `StructuralIdentity`,
boundary objects, `StructuralGraph`, and Mermaid/DOT renderers remain unchanged.
The periodic inventory still contains 20 elements. Application, tool, host, and
backend nodes in a snapshot are software/evidence entities, not extra elements.

The rc1 application graph was richer than its formula projection, and its
fingerprint was described too broadly. The corrected distinction is:

| Representation | Purpose |
| --- | --- |
| ASM structural identity | Existing elements, composition, gates, input boundaries, and delegation, with source coverage diagnostics |
| Application graph | Stable software component IDs, declared relationships, approval configuration, host identity, and configured targets |
| Inventory and observations | Evidence about a particular build/profile/scenario; separate from source-derived structural identity |

`project_identity()` now includes known `A_2` delegation and configured generic
`I_ext→E_s` entry boundaries. `project_graph()` and snapshot Mermaid/DOT output
use the existing `StructuralGraph.from_identity()` implementation. Membership
does not manufacture containment, a backend name does not establish a sandbox,
and a conditional route does not by itself establish `A_s`. Unsupported entries
remain diagnostics instead of producing invented execution-state elements.

The JSON field `semantic_fingerprint` is an **application graph fingerprint**.
It is not a second definition or a canonical hash of the paper's
implementation-independent structural identity. An approval decision set can
change this fingerprint without changing the projected elements and boundaries.
Observed host or tool outcomes cannot change the source-derived identity.
See [the projection contract](APPLICATION_SNAPSHOTS.md#application-graph-and-asm-structural-projection).

## Two pinned development projects

| Project | Source revision(s) | Scope selection |
| --- | --- | --- |
| [InternAgent](https://github.com/AldazRafa/intern-agent/tree/2df2d3c97f2820c029515d66f6aff353c97d63eb) | `2df2d3c97f2820c029515d66f6aff353c97d63eb` | Actual `agent()` entry and secondary `build_agent()` factory; exact configured application-record symbol |
| [kagent](https://github.com/kagent-dev/kagent/commit/872e745269ff53717c0811b9cb9b19b9dc469a2f) | Parent `c9dd910ee46acfbd10e77f246fe4977f7d5146c6`; head `872e745269ff53717c0811b9cb9b19b9dc469a2f` | Native sample graph selected from actual CLI wiring; separate deployment CLI and host component diagnostic scopes |

The static runs do not import either application's Python. The manually scored
source claims, exact source hashes, configurations, commands, snapshots, and
comparison output are archived. These are two development projects, not a new
held-out benchmark. Counts below must not be presented as general accuracy.

| Static source evaluation | First rc1 retest | Corrected rc2 retest |
| --- | --- | --- |
| InternAgent, nine claims over original and two local controls | 0 correct, 0 wrong, 9 unknown | **7 correct, 0 wrong, 2 unknown** |
| kagent, 17 claims across graph, model bindings, custom approval, mock effect and host patch | 7 correct, 0 wrong, 10 unknown | **8 correct, 0 wrong, 9 unknown** |

First-run evidence is in [InternAgent rc1](validation/public-projects-first/internagent/summary.json)
and [kagent rc1](validation/public-projects-first/kagent/result.json).
The final installed-wheel results are [InternAgent rc2](validation/public-projects-final/internagent/summary.json)
and [kagent rc2](validation/public-projects-final/kagent/result.json).

## InternAgent findings

The selected entry follows `agent()` into `build_agent()`. Rc1 discarded that
construction. Rc2 follows the bounded no-argument factory chain and preserves
the supported literal tool and approval declarations despite unresolved MCP,
middleware, and initialization behavior.

| Source variant | Tool registration | Approval requirement | Configured record write |
| --- | --- | --- | --- |
| Original public source | Present | Present | Present |
| Local removal of the literal HITL middleware entry | Present | Unknown | Present |
| Local removal of the direct record-write operation | Present | Present | Unknown |

The original's analyzed formula is:

```text
E_s-(G_c·W_m·(W_t+F_s)[gated]·(C_t+E_x))
```

`F_s` follows exact `pathlib` type evidence for the configured write receiver,
including `resolve()`, `parents[index]`, and literal path composition. ASM neither
evaluates the path nor accesses that application's record file.

![Partial source-derived InternAgent identity](validation/public-projects-final/internagent/identity.svg)

This is the analyzed portion, rendered by the unchanged ASM drawing code.
Unknown MCP, middleware, checkpoint and host behavior are retained in the
[projected identity diagnostics](validation/public-projects-final/internagent/identity.json).
The drawing is also available as
[Mermaid](validation/public-projects-final/internagent/identity.mmd) and
[Graphviz DOT](validation/public-projects-final/internagent/identity.dot).

The two negative controls remain **UNKNOWN, exit 3** under the required source
policy. Removing one literal gate does not establish that custom middleware
cannot gate the tool. Removing one direct write does not establish the absence
of all effects in its remaining opaque code. Both controls expose lost known
evidence, but neither receives a confirmed violation or a passing result. This
is a limitation of current inference, not successful detection of every defect.

The independent review also found a nested-factory mutation counterexample:
an outer factory cleared a tool list before returning an inner factory. The
adapter now retains the caller's initializer context, with a regression test
preventing that path from incorrectly passing registration policy.

## kagent findings

Rc2 recovers all eight frozen graph claims: the native builder, compiled entry,
two named nodes, and four route relationships. This includes the imported `END`
sentinel as a conditional-map key and destination.

The graph node bodies, two model-bound tool advertisements, custom approval
control flow, and mock tool effect remain unresolved. `bind_tools()` alone is
not proof that the host executes those tools. The sample's `delete_file` returns
a message claiming deletion; its name and success text do not establish a
filesystem effect.

The sample graph file is byte-identical across the host patch. Static snapshots
do not derive the changed host semantics. The graph, CLI and host diagnostic
comparisons all remain **UNKNOWN, exit 3**. A changed repository source digest
is provenance, not detection of the host fix.

### Separate observations of actual host code

We also executed the unchanged parent/head host modules in a controlled probe.
The graph, queue, controller, persistence and server boundaries were in-memory
test doubles; no hosted model, server, Kubernetes deployment, real storage
action or host UI ran. This is separate from the static source score.

| Scoped host change | Parent | Patched head |
| --- | --- | --- |
| IDs for middleware approval requests | ID-less requests omitted | Correlation IDs generated |
| Resume translation | Raw approval response forwarded | Ordered decisions and per-interrupt maps delivered |
| Multiple pending interrupts | Only first request included | Both requests included |
| Request context | Factory argument unsupported | Context passed through actual application/executor code |
| Text content blocks | No text artifact | Text block forwarded |

The head passes **15/15 unchanged upstream tests** and all five scoped probe
checks. The parent passes its eight existing executor tests and one of the same
two converter tests; the content-block assertion fails as expected. Each
revision uses a fresh interpreter and verified source hashes. Python network and
process-launch audit restrictions were active. These measurements do not turn
ASM's static host unknowns into passing facts or prove the full deployed path.

See [the host probe report](validation/public-projects-final/kagent-host-probe.md)
and [machine-readable observations](validation/public-projects-final/kagent-host-probe.json).

## Reproduction

Run against an installed candidate, using a separate empty report directory:

```bash
python tests/run_public_project_evaluation.py --project internagent --asm-python /path/to/asm-env/bin/python --output results/internagent
python tests/run_public_project_evaluation.py --project kagent --asm-python /path/to/asm-env/bin/python --output results/kagent
```

These explicit manual runs fetch only the pinned public revisions. Add
`--source /path/to/existing/repository` to use local Git objects without fetching.
The optional host probe requires its own dependencies and is described in its
report. It executes upstream code; the static runner does not.

The candidate is suitable for inspecting supported source structure and blocking
requirements that remain unknown. Complete custom middleware, dynamic tool
loading, arbitrary node behavior, and host/deployment evidence still require
additional supported patterns or explicitly scoped evidence producers.
