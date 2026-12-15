# Expanded public-application evaluation and merge decision

**Scope clarification after the agent-level review:** this report measures
configured application entrypoints and relationships. Its zero-recovery rows
are not measurements of whether ASM can derive formulas for underlying agent
definitions. The legacy extractor already emits some parent formulas in those
repositories, with substantial gaps. The [agent formula evaluation](AGENT_FORMULA_EVALUATION.md)
uses that more appropriate primary unit and preserves the baseline failures.
The application results below remain unchanged as a separate layer of evidence.

## Decision

The corrected **0.3.0rc3** candidate is suitable for merging as a partial source
and evidence foundation. These measurements do **not** establish broad
LangChain-family application support or a general DNA test for agent code.

The extra public-repository tests found a real correctness defect in rc2:
unmodeled node-return routes could be treated as confirmed route removals. The
merge was held while that defect was reproduced, corrected, and independently
verified against an installed rc3 wheel. The original measurements remain
available, including the failure. The correction changes coverage and comparison
certainty; it does not add extraction patterns tailored to these applications.

## Selection and frozen scope

Repository popularity helped select recognizable applications, while architecture
and language determined their test scope. Star counts below are GitHub metadata
observations on December 13, 2026, not a ranking or evidence of quality. Each
selected commit and source oracle was frozen before its first ASM invocation.

| Repository | Stars observed | Pinned revision | Actual selected scope |
| --- | ---: | --- | --- |
| [Open Deep Research](https://github.com/langchain-ai/open_deep_research/tree/1b7d2e80db9faa586165c60e09096dbbfd483a64) | 12,672 | `1b7d2e80db9faa586165c60e09096dbbfd483a64` | Archived main; `langgraph.json` selects `src/open_deep_research/deep_researcher.py:deep_researcher` |
| [Open SWE / Robin](https://github.com/langchain-ai/open-swe/tree/4205507f27ad29e1f48ce4a4b89e84054b3d7bef) | 11,309 | `4205507f27ad29e1f48ce4a4b89e84054b3d7bef` | Current Managed Deep Agents deployment, `mda/agent.py:agent` |
| [DeerFlow](https://github.com/bytedance/deer-flow/tree/b11bcfe94a6bbb29eb21bb3b7fc15608dcdf39a5) | 86,404 | `b11bcfe94a6bbb29eb21bb3b7fc15608dcdf39a5` | Published `make_lead_agent(config)` factory; current Gateway `assemble_lead_agent(config)` measured separately |
| [GPT Researcher](https://github.com/assafelovic/gpt-researcher/tree/38bfe6814ef48dd9b8787b5f851a3c18236848ef) | 31,163 | `38bfe6814ef48dd9b8787b5f851a3c18236848ef` | Deployed `multi_agents/agent.py:graph`; documented Deep Agents `build_agent(task, run_dir)` measured separately |
| [AI Hedge Fund](https://github.com/virattt/ai-hedge-fund/tree/4b9a91e472baa05fe7c6fed0804fee8370b2fdb0) | 65,100 | `4b9a91e472baa05fe7c6fed0804fee8370b2fdb0` | Actual `hedge_fund/run.py:main`; custom Python orchestration using LangChain model clients |

AI Hedge Fund is a separate scope challenge. Its current implementation does not
use a native LangGraph, LangChain agent, or Deep Agents constructor. It is not
included in the summary of four applications with framework-provided orchestration.

TradingAgents was also inspected at
[`1441337941cfca71085719daa1997cb3a4335694`](https://github.com/TauricResearch/TradingAgents/tree/1441337941cfca71085719daa1997cb3a4335694).
Current main is TypeScript with Vercel AI SDK, rather than a Python LangChain
application. It was [excluded before ASM execution](validation/popular-projects-first/tradingagents-exclusion.json).
Its historical Python implementation was not substituted to obtain a result.

Open SWE's root LangGraph aliases serve legacy read-only threads, so the test
uses its active managed deployment. DeerFlow's two real entrypaths and GPT
Researcher's two application implementations remain separate scopes within their
respective repositories. No synthetic zero-argument wrapper, transformed source,
or fabricated runtime parameter was introduced to make an entry easier to read.

## Method and interpretation

The [frozen manifest](../tests/fixtures/popular_projects_manifest.json) records
exact revisions, source roots, configurations, source hashes, oracle hashes and
first-result paths. The oracles describe manually proved positive source
relationships and their conditions. They do not assert that a particular runtime
branch executed, a model call succeeded, an approval was enforced, or a write
reached a real sink.

The first runs used the unchanged installed rc2 wheel. The corrected runs used a
fresh installed rc3 wheel on the same commits, configurations and labels. ASM
read the selected Python sources without importing the applications, installing
their dependencies, calling a model or running their services. These are
application-source tests, not live end-to-end application tests.

Missing structure scores **unknown**, not absent. Snapshot exit 0 means a valid
artifact was produced. Blocking self-comparison exit 3 means incomplete evidence
prevents a pass. None of these source-only applications supplies a failing
approval-policy denominator, so no false-pass percentage is estimated from them.

The ODR selector script recognizes positive matches and missing claims; it does
not independently detect every wrong assertion. A separate review checked all
emitted nodes, edges, facts, formulas and coverage. That review found the routing
defect outside the 20 frozen positive labels. The reproduction runner refuses to
automatically score newly emitted assertions: changed assertions require another
independent review of the unchanged labels. The optional future delegation
selector also needs its target reviewed before any newly positive result could
count as recovery.

## Measured application results

Both candidates recover the same positive source claims. Rc3 corrects the
routing-completeness defect described below. Counts apply to the selected source
labels, not to every capability in a repository.

| Application scope | Frozen claims | Correct in rc3 | Wrong on these labels | Unknown | Main remaining boundary |
| --- | ---: | ---: | ---: | ---: | --- |
| Open Deep Research | 20 | 12 | 0 | 8 | Node-return routing, reachable researcher invocation and compile-call provenance |
| Open SWE current managed entry | 15 | 0 | 0 | 15 | Custom cache decorator, managed factory and runtime context/catalog |
| DeerFlow published entry | 12 | 0 | 0 | 12 | Required factory configuration and dynamic assembly |
| GPT Researcher primary LangGraph entry | 20 | 0 | 0 | 20 | Instance-method construction and reassigned compiled graph |
| AI Hedge Fund custom orchestration challenge | 13 | 0 | 0 | 13 | Custom CLI/Fund pipeline; LangChain model clients alone do not identify an agent factory |
| DeerFlow Gateway entry, separate repeat scope | 12 | 0 | 0 | 12 | Required assembly configuration; same claims, not counted twice |
| GPT Researcher Deep Agents entry, separate implementation | 9 | 0 | 0 | 9 | `build_agent(task, run_dir)` requires arguments |

All seven selected scopes produce valid snapshot artifacts and return
**UNKNOWN, exit 3** on blocking self-comparison. None receives a full application
pass. No application execution, inventory or host outcome is inferred from the
source. The all-unknown rows are coverage failures, even though uncertainty is
represented correctly and the commands do not crash.

Open Deep Research yields its main and nested supervisor graph, six named action
registrations, and four literal route declarations. The independent review
verified all 11 emitted nodes and 11 edges, including configured membership and
boundary nodes. The analyzer does not recover the researcher graph called from a
node body or the `Command` destinations. Its formula projection remains partial.
The compile-call provenance label also remains unknown because that evidence is
not attached to the graph node; a correct constructor location does not satisfy
that stronger label.

Open SWE stops at `UNRESOLVED_FACTORY_DECORATOR`. DeerFlow and the GPT Researcher
Deep Agents factory stop at `FACTORY_REQUIRES_ARGUMENTS`. GPT Researcher's deployed
graph stops at `UNSUPPORTED_COMPONENT`; AI Hedge Fund's actual CLI stops at
`FACTORY_RETURN_NOT_UNCONDITIONAL`. These snapshots contain configured identity
and unresolved placeholders, with empty formulas. Placeholders do not count as
recovered agent structure.

Open SWE also declares Python 3.14 and an external managed-package path absent
from its public checkout. The run stops before deeper source analysis; it does
not demonstrate support for that runtime or dependency closure. GPT Researcher's
secondary `deep_agents/requirements.txt` is preserved by the oracle but absent
from the root-only snapshot dependency list. Resolved dependencies stay unknown.
A clerical README line reference is corrected in a [separate citation note](validation/popular-projects-first/gpt-researcher-citation-note.json),
without modifying the frozen labels or measured results.

## The routing defect that blocked rc2

Open Deep Research uses `Command(goto=...)` inside opaque graph nodes. Rc2 retained
the literal builder edges and reported the node effects as unknown, but also
marked the enclosing routing area complete. Comparison used routing coverage
when deciding whether a missing route was a confirmed removal. Effects-only gaps
did not protect that decision.

The independent minimal control starts with `add_edge("a", "b")`. Its head removes
that declaration and returns `Command(goto="b")` from node `a`. The source still
contains the same destination, but the adapter does not inspect that return
channel. It cannot establish that the route disappeared.

| Result on identical frozen source inputs | Rc2 | Rc3 |
| --- | --- | --- |
| Apparent literal-edge removal | Confirmed | Unknown |
| `drifted` | `true` | `false` |
| Blocking comparison exit | 2 | 3 |
| Comparison status | Changed | Unknown |
| Literal nodes, edges and application fingerprints | Preserved for each source | Identical to rc2 for each source |

The nine-line source correction records
`GRAPH_NODE_RETURN_ROUTING_NOT_MODELED` on native actions and their enclosing
graph. It covers opaque functions, unknown actions, tool results and compiled
children that may use `Command.PARENT`. It retains literal routes while keeping
absence unknown. It does not claim that the complete runtime graphs are equal.

Four focused regressions failed before the fix and pass afterward. The separate
installed-wheel probe reproduces the original failure with rc2 and the corrected
unknown result with rc3. It is now part of the snapshot-acceptance CI job.
The [independent final audit](validation/popular-projects-final/independent-audit.json)
records 12 successful checks. No original source oracle or first-run output was
changed to improve the result.

## Existing release evidence retained

The installed rc3 wheel passes all **268 regression tests**. The unchanged
controlled F00-F05 cases pass their fixture expectations, with zero false passes
on the 14 named negative comparisons. Their 17 comparisons include two policy
passes, three confirmed violations and twelve unknowns. This remains a different
denominator from the public positive-source labels and the routing control.

The original-project regressions retain **7 correct / 2 unknown** for InternAgent
and **8 correct / 9 unknown** for kagent, with no wrong determinations on those
labels. The prior frozen local-deep-researcher holdout remains **12 correct /
3 unknown**, with no extra wrong topology or runtime claims. Blocking incomplete
comparisons remain unknown. Only the intended native routing coverage changes.

The original 20-element inventory, formula AST, theoretical identity, boundary
objects and drawing code remain unchanged. This release corrects what source
evidence permits ASM to conclude. It does not change the theoretical meaning of
an element or disguise unrecognized structure with a drawing.

## What the next coverage work must achieve

| Priority | Work | Measurable acceptance |
| --- | --- | --- |
| 1 | Bounded factory arguments and instance construction | Recover actual DeerFlow and GPT Researcher construction roots with configuration provenance; retain unknown branch values and negative mutation controls |
| 2 | Managed construction contract | Recover Open SWE's real managed definition with explicit decorator, package, context and catalog boundaries |
| 3 | Native return routing | Recognize supported `Command`, `Send` and parent routes; keep all unmodeled return channels unknown |
| 4 | Build-scoped effective inventory | Reconcile dynamic tools, middleware, skills, subagents and backend assembly against the exact source/profile/dependency envelope |
| 5 | Wider validation | Add fresh whole-project holdouts and labeled capability-removal, approval and sink controls before claiming broad DNA-test reliability |

These measured repositories are now development cases. Repeating them can show
regression or improved coverage, but it is not a new independent generalization
test. No single aggregate accuracy percentage is justified by this small,
heterogeneous set.

## Reproduction and artifacts

The immutable [rc2 first-run archive](validation/popular-projects-first/) and
[rc3 corrected archive](validation/popular-projects-final/) include full snapshots,
comparisons, configurations, source oracles, analyzer hashes and commands. The
[original-project rc3 summaries](validation/original-projects-rc3/) and
[prior holdout rc3 result](validation/heldout-rc3/result.json) preserve regression
evidence separately.

From an ASM checkout, with an installed candidate wheel:

```bash
python tests/run_popular_project_evaluation.py --project open-deep-research --asm-python /path/to/installed/python --output /tmp/new-odr-report
```

The explicit command fetches the pinned public commit and exports tracked source
into a temporary directory. Add `--source /path/to/local/git/checkout` to use the
local pinned git object with no fetch. Project choices are `open-deep-research`,
`open-swe`, `deer-flow`, `gpt-researcher`, and `ai-hedge-fund`. Use a new output
directory for each run. The runner verifies frozen source/oracle hashes and
preserves unknown results. Exit 4 means emitted assertions changed and need an
independent review; it is not an application pass.

Reproduce the general routing control without any public clone:

```bash
python tests/run_routing_soundness_probe.py --asm-python /path/to/installed/python --output /tmp/new-routing-report
```

The default expectation is the corrected unknown result. `--expect confirmed`
exists only to reproduce the documented rc2 defect. Regenerate both comparison
sides and scoped evidence under the same adapter version; rc2 and rc3 snapshots
must not be mixed.
