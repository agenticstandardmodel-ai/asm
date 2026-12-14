# Reliable formulas for underlying agents: rc5 milestone

Prepared December 14, 2026. This candidate follows the still-open rc4 work in
[PR #24](https://github.com/agenticstandardmodel-ai/asm/pull/24), based on
`b9d6c934654dbd099e9457aa1d871a4f16d9cf86`. The implementation unit is an
underlying agent and its capability-contributing construction. Whole-application
closure is not a prerequisite for deriving its supported structure.

This is a bounded implementation increment across LangChain, LangGraph and
standard Deep Agents. It is not universal LangChain-family coverage, a runtime
effect measurement or a package publication. The public corpus remains six
previously inspected development repositories, with ten selected source scopes.
It is not an untouched holdout or a repository-wide agent census.

## Implemented behavior

| Area | Implemented result | Evidence boundary |
| --- | --- | --- |
| Manuscript conformance | Explicit `Motifs` for terminal/propagating, gated/ungated and write reversibility; corrected notation documentation and graph/rendering support | Omission is unexamined; propagation and reversal are representable but not automatically derived |
| Multiple effects | One callable can own independent supported `R_t+F_s` and `W_t+F_s` effects, each with source sites and conditions | The effect group belongs to one tool invocation; it does not create two independently callable actions |
| Source evidence | Exact supported `pathlib` receiver/method witnesses, source hash/line, owning agent, gate configuration and branch conditions | Witnesses establish a bounded source claim, not actual execution or successful writes |
| Closure binding | Bounded local/imported factories returning one or several closures, including exact tuple unpacking | Captured configuration, opaque dependency behavior and initialization remain explicit unknowns |
| Native LangGraph | Import-verified model/tool feedback core, message-state read/update, routes and bounded executor ownership | Ordinary workflow nodes, model-only utilities, schema-only bindings and ambiguous ownership do not become proved agent capabilities |
| Configuration | `bindings=` and `--bindings` select supported literal factory parameters and branch-specific inventories | No target execution, environment reads or unexpanded framework/profile defaults; mutation/escape invalidates stale scenario values |
| Structural comparison | Exact attributed graph isomorphism independent of names, source paths and independent order, retaining effect grouping, containment and delegation | Matching partial formulas cannot establish full equivalence; unknowns remain explicit |

The [theory conformance matrix](THEORY_CONFORMANCE.md) maps every inventory
element and promised relation/motif to its representation, derivation evidence,
unknowns and tests. The inventory remains provisional at twenty elements. No
documented counterexample in this work requires a new recurring architectural
function. Parser gaps were not converted into new elements. Full protocol-surface
rendering, load-bearing double bonds and curly-brace constraint rendering remain
documented notation gaps.

## InternAgent: independently stated expected structure

The pinned [`track_application` source](https://github.com/AldazRafa/intern-agent/blob/2df2d3c97f2820c029515d66f6aff353c97d63eb/backend/app/agents/orchestrator.py)
first rejects an invalid status, conditionally reads the application tracker
when the file exists, prepares rows, creates its parent directory and writes the
updated tracker. The containing LangChain construction supplies an approval
configuration for that tool.

| Claim | Expected source witness | rc5 representation |
| --- | --- | --- |
| Tool owner | `build_agent` registers `track_application` | One registration and one invocation group |
| Read effect | `APPLICATIONS.read_text(...)`, line 65; exact imported `Path` receiver | `R_t+F_s` with its own witness |
| Read conditions | Status validation falls through; `APPLICATIONS.exists()` is true | Two explicit conditions on the read site |
| Write effect | `APPLICATIONS.write_text(...)`, line 68 | `W_t+F_s` with a different witness |
| Write condition | Status validation falls through | Condition retained independently of the read's existence test |
| Approval scope | `HumanInTheLoopMiddleware` configured for `track_application` | Both effects refer to the same configured tool-invocation gate |
| Remaining operations | `mkdir`, JSON calls, comprehension and other opaque behavior | Explicit unresolved effect coverage; the two recovered effects are not a closed inventory |
| Motifs | No closed downstream-consumer or restoration proof | Propagation and reversibility remain unexamined |

The previous formula contained the supported write. The new supported projection
is:

```text
E_s-(G_c·W_m·(R_t+F_s)[gated]·(W_t+F_s)[gated]·(C_t+E_x))
```

`[gated]` records the configured gate, not measured enforcement. `C_t+E_x` is the
standard parent response convention, not an independently measured send. The
formula's conditions, evidence and unknowns are retained in JSON alongside the
existing ASM drawing.

## Pinned public results

The source manifest and revisions are unchanged from rc4. The new manual
[milestone oracle](../tests/fixtures/agent_milestone_oracle.json) distinguishes
standard constructor discovery, native discovery, callable resolution and exact
effects. It was established from inspected development sources before the final
installed-wheel replay. Unexpected native sites are additionally visible in the
legacy runner's `unreviewed_extra_sites`; the companion oracle and independent
native review supply their explicit review rather than silently rewriting the
original standard-constructor denominator.

| Measurement | rc4 preserved baseline | rc5 installed-wheel replay |
| --- | ---: | ---: |
| Public repositories | 6 | 6 |
| Selected source scopes | 10 | 10 |
| Frozen standard constructor sites recovered | 7 / 7 | 7 / 7 |
| Recognized native agent definitions | 0 | 3 |
| Top-level source definitions | 7 | 10 |
| Composite formulas | 8 | 11 |
| Scopes with no formula | 4 | 2 |
| Complete definitions | 0 | 0 |
| Source-proven operation/substrate rows | 1 | 2 |
| GPT Researcher closure registration occurrences resolved | 0 / 3 | 3 / 3 |

| Public source scope | Definitions / formulas | Exact effect rows | Resolved tool occurrences | Result and unresolved coverage |
| --- | ---: | ---: | ---: | --- |
| internagent / copilot | 1 / 1 | 2 | 1 | **Partial.** dynamic MCP inventory; middleware; checkpointer retention; mkdir and opaque effects; propagation and reversal |
| deer-flow / lead | 2 / 2 | 0 | 0 | **Partial.** dynamic conditional tool inventory; middleware; runtime configuration |
| deer-flow / subagent | 1 / 1 | 0 | 0 | **Partial.** dynamic child tools; runtime configuration |
| deer-flow / sdk_factory | 1 / 1 | 0 | 0 | **Partial.** factory parameters; dynamic inventory |
| deer-flow / embedded_client | 1 / 1 | 0 | 0 | **Partial.** instance configuration; dynamic inventory |
| gpt-researcher / deep-agent | 1 / 2 | 0 | 3 | **Partial.** opaque research effects; closure task source and cost tracker; Deep Agents version and model profiles |
| gpt-researcher / native-chief-editor | 0 / 0 | 0 | 0 | **Unsupported.** method-based agent and workflow ownership |
| open-swe / managed-agent | 0 / 0 | 0 | 0 | **Unsupported.** managed define_deep_agent contract |
| kagent / hitl-agent | 1 / 1 | 0 | 2 | **Partial.** custom approval enforcement; datetime effects; formatted no-op return; checkpointer retention |
| open-deep-research / native-research-agents | 2 / 2 | 0 | 0 | **Partial.** dynamic tool and schema dispatch; late-bound native delegation; model configuration; runtime routes |

Every expected scope-specific check passed, including unsupported scopes remaining unsupported and all new source witnesses resolving to the pinned files. Passing an abstention oracle does not make that scope supported. The [machine-readable summary](validation/agent-formulas-rc5/summary.json) contains per-row checks, formulas, exact effects and unresolved coverage. Raw per-project outputs and command receipts are in the same directory.


## What the public measurements do and do not establish

The recovered native units are kagent's model/tool loop and Open Deep Research's
supervisor and researcher loops. Open Deep Research's outer workflow is not
counted as another agent. Its supervisor-to-researcher invocation is retained as
an unresolved late-bound delegation candidate. A source-supported `A_2` is still
present for GPT Researcher's literal Deep Agents child; no native delegation is
invented to improve the count.

GPT Researcher's three registered occurrences now resolve to two distinct
closure-produced callables. Their research internals still pass through opaque
dependencies and captured task configuration. Their operation/substrate rows
remain explicitly heuristic. They do not count as exact effect recovery.

kagent's function named `delete_file` only returns a descriptive formatted
message. rc5 does not promote that message to an actual filesystem write. The
formatting and custom approval handler remain unresolved source coverage. A
configured breakpoint or an `interrupt()` call alone does not prove that every
tool effect is gated.

DeerFlow's dynamic factories remain core-only. GPT Researcher's method-based
Chief Editor construction and Open SWE's managed `define_deep_agent` contract
remain unsupported. These failures are kept in the denominator and in the raw
reports. No complete agent-equivalence or read-only certificate follows from the
replay, and there are no live model calls or executions of target Python.

## Validation and review

| Validation | Observed result |
| --- | --- |
| Isolated installed-wheel regression suite | **469 passed**, zero failures; [receipt](validation/agent-formulas-rc5/installed-wheel-pytest.txt) |
| Pinned public oracle and source-witness checks | **All ten scopes match their explicit expectations**; two remain unsupported and zero definitions are complete |
| Installed/wheel/source module parity | Every packaged Python module matches the inspected source; [hashes and protected files](validation/agent-formulas-rc5/validation.json) |
| Target framework installation or execution | No LangChain, LangGraph or Deep Agents in the consumer; no target Python or model calls |
| Original inventory and legacy source adapters | Twenty elements unchanged; snapshot source/model and legacy adapters unchanged from rc4 |

The first installed-suite attempt exposed a test-helper import incompatible with isolated pytest collection; the helper now loads from its explicit test-file path. The first full public replay also exposed an overly conservative nested-call escape rule: passing `read_text()` contents to `json.loads` was mistaken for passing the Path receiver itself, hiding InternAgent's later write. The correction distinguishes returned contents from escaped Path objects and is covered by a dedicated regression. The [first replay](validation/agent-formulas-rc5/first-replay/summary.json), its source hashes, raw reports and collection failure remain preserved. The final replay above uses the corrected installed wheel.

The installed-wheel [Mermaid drawing](validation/agent-formulas-rc5/internagent-formula.mmd) and [DOT drawing](validation/agent-formulas-rc5/internagent-formula.dot) show the two configured-gate couplings. Their [coverage output](validation/agent-formulas-rc5/internagent-drawing-coverage.txt) remains separate from the drawing.


Focused controls cover conditional read/write ownership, same-tool gates,
literal and formatted no-op replacements, misleading names, receiver mutations,
aliases, file moves, closure captures, tuple unpacking, configuration mutation and
escape, and refactoring/architecture changes. Native tests distinguish feedback
agents from ordinary workflows, disconnected cycles, dead updates, mutated
dispatch and mismatched state channels. Structural comparison retains callable
grouping and delegation topology even when condensed formulas happen to match.

Independent reviews found defects during development and turned them into
negative controls. Their first failures, repairs and remaining abstentions are
preserved in [effect/configuration review](validation/agent-formulas-rc5/independent-effect-review.md),
[native recognition review](validation/agent-formulas-rc5/independent-native-review.md)
and [structural comparison review](validation/agent-formulas-rc5/independent-equivalence-review.md).

Unit-test counts establish regression behavior for supported patterns. The
public replay establishes measured coverage of these pinned scopes. Neither is
an estimate of general source-analysis accuracy, proof of ontology adequacy, or
a measurement of practitioner usefulness.

## Reproduction

Build and install the wheel in a separate environment; keep the six pinned
repositories in a directory named by their manifest project IDs. The runner
exports the exact Git revisions and checks source hashes before invoking the
installed CLI in isolated mode.

```bash
python -m build
python -m venv /tmp/asm-consumer
/tmp/asm-consumer/bin/python -m pip install dist/*.whl
python tests/run_agent_milestone_evaluation.py \
  --source-root /path/to/pinned-repositories \
  --asm-python /tmp/asm-consumer/bin/python \
  --output /tmp/asm-milestone-results
```

Output directories must be new. The runner preserves command receipts, raw JSON,
analyzer-module hashes, per-project reports, source-witness checks, failures and
the full unresolved coverage. `--fail-on-incomplete` produces exit 3 for partial
definitions and exit 1 for unsupported scopes; these are expected coverage
outcomes, not suppressed CLI failures.

## Remaining milestone work

| Remaining work | Concrete evidence needed |
| --- | --- |
| Dynamic factories and native method construction | Bounded source contracts for each recurring binding form, with mutation/ownership negatives |
| Version/profile-aware effective harness | Version-pinned profile registration, tool filtering, middleware contributions and per-child model selection; source literals alone do not establish deployment configuration |
| Native delegation | Resolve compiled child binding and parent-relative boundary without requiring whole-application closure |
| Propagation and restoration | Consumer, persistence, restoration-scope and conditional-path rules from the conformance matrix |
| Generalization | Freeze the candidate before choosing fresh holdouts; score discovery, effect/relationship accuracy, abstention and false claims separately |
| Product usefulness | Compare architectural review correctness and effort with a tool list and ordinary source review |

The next increment should work from these measured gaps rather than expanding
the inventory to compensate for unresolved parsing or binding.
