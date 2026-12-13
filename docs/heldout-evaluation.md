# Independent held-out application evaluation

## Frozen application and scope

The whole `langchain-ai/local-deep-researcher` project was selected on December 13,
2026, before testing the new source adapter. It is held out from fixture-driven
adapter development. The independent reviewer selected commit
`96555649619b9c482442f2cba043312bd7692507` and hand-labeled 15 structural claims in
[`heldout_manifest.json`](../tests/fixtures/heldout_manifest.json).

The upstream [`langgraph.json`](https://github.com/langchain-ai/local-deep-researcher/blob/96555649619b9c482442f2cba043312bd7692507/langgraph.json)
selects `src/ollama_deep_researcher/graph.py:graph` under deployment name
`ollama_deep_researcher`. The graph is constructed from five explicit nodes,
five fixed routes, and one conditional route. Its two possible destinations
appear in a `Literal` return annotation and literal returns in a routing
function. An analyzer that supports only explicit conditional path maps must
report those destinations as unknown.

The manifest records SHA-256 hashes of the entry source, deployment configuration,
and dependency declaration. The project is analyzed as source only. No upstream
application, model, search service, or external write is executed.

## Hand-labeled expectations

| Claim group | Count | Source basis |
| --- | ---: | --- |
| Native LangGraph constructor and selected compiled entry | 2 | `StateGraph(...)`; selected builder's `.compile()` |
| Named graph nodes | 5 | Literal `add_node` registrations |
| Fixed graph routes | 5 | Literal `add_edge` registrations, including `START` and `END` |
| Conditional routing registration | 1 | `add_conditional_edges("reflect_on_summary", route_research)` |
| Conditional destination possibilities | 2 | Routing function's `Literal` annotation and return statements |
| **Eligible structural claims** | **15** | Each claim is scored separately |

No claim about the observed host approval path, durable application-record writes,
or resolved dependency versions is admissible from these source files alone.
The declared requirement `langgraph>=0.2.55` is a version range, not evidence of an
installed version. The application chooses a search provider and local-model
provider from runtime configuration; those effective choices remain unknown.

## First blind wheel evaluation

The independent reviewer ran the installed `0.3.0rc1` candidate wheel outside the
repository working directory. The immutable input labels were not changed and
the held-out project was not used to tune the implementation. The complete
[scored result](validation/heldout-first/result.json),
[snapshot](validation/heldout-first/snapshot.json), and
[comparison](validation/heldout-first/comparison.json) preserve this first run.
The report includes installed analyzer module hashes because subsequent fixes
can change a development candidate before publication.

This archived run used the provisional adapter identifier `langchain-family/1`.
It is a **pre-final development contract**. The finalized candidate uses a new
adapter identifier after schema and formula hardening; old archived snapshots
must not be compared against newly generated snapshots. Regenerate both sides
with the same final analyzer. The frozen application and 15 evaluation labels
remain unchanged.

| Measure | First blind result | Final wheel regression |
| --- | ---: | ---: |
| Total applications | 1 | 1 |
| Recognized applications | 1 | 1 |
| Eligible structural claims | 15 | 15 |
| Correct determinations | 12 | 12 |
| Wrong determinations | 0 | 0 |
| Unknown determinations | 3 | 3 |
| Additional wrong topology claims | 0 | 0 |
| Unsupported observed or inventory claims | 0 | 0 |
| Known failing approval requirements in this holdout | 0 | 0 |
| False passes on known failing approval requirements | Not applicable | Not applicable |

The selected native graph, compiled entry, five named nodes, and five fixed
routes were recovered. The analyzer pointed to the conditional registration at
line 295 with `UNRESOLVED_CONDITIONAL_ROUTES`. That diagnostic does not establish
the full named router relationship or either destination, so those three
claims remain unknown. They were not promoted to correct merely because the
source line was found.

Comparing the snapshot with itself using `--fail-on-drift` returned **exit 3** and
an **UNKNOWN** comparison. Identical incomplete fingerprints did not receive a
blocking pass. The five node bodies, host evidence, and resolved dependencies
also remained explicitly unknown. No runtime observation was inferred.

The final installed `0.3.0rc1` wheel, using adapter
`langchain-family/0.3.0rc1`, reproduced these results after the independent
adversarial fixes. Its separate [result](validation/heldout-final/result.json),
[snapshot](validation/heldout-final/snapshot.json), and
[comparison](validation/heldout-final/comparison.json) record the final analyzer
module hashes. The final blocking self-comparison also returned **UNKNOWN,
exit 3**. Both sides were regenerated with the final analyzer. This repeat is a
regression confirmation, not a second independent application or new
generalization evidence. Neither the frozen labels nor the public project was
changed to improve the score.

This source-only project has no labeled failing approval scenario, so its
false-pass denominator is zero. The F00-F05 controls supply that separate
denominator. Results from one held-out project cannot establish general support
for every application using these frameworks.

## Reproduce without importing the public application

Prepare a checkout at the manifest's exact commit. Then use the Python
interpreter from an environment containing an installed ASM wheel:

```bash
python tests/run_heldout_evaluation.py --checkout /path/to/local-deep-researcher --output /tmp/asm-heldout-result
```

The runner checks the commit and frozen file hashes, invokes ASM in isolated
Python subprocesses outside the source checkout, scores the 15 labels, and saves
the raw snapshot and comparison. It neither installs the public application's
dependencies nor executes the application. A future release's improvements
should be assessed on additional whole-project holdouts before claiming broader
coverage; repeated runs here are regression checks, not fresh generalization
evidence.

## Framework facts that constrain the adapters

- [LangChain human-in-the-loop](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
  separates a configured interrupt map from the checkpointer, caller thread, and
  corresponding resume decision. A `when` predicate makes an interrupt
  conditional. Batched requests preserve action-decision ordering.
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
  require the caller to receive the interrupt and resume the same persisted
  thread. Node code before an interrupt can run again on resume. A syntactic
  interrupt does not prove that every path to a write is approved.
- [Deep Agents subagents](https://docs.langchain.com/oss/python/deepagents/subagents)
  may override tools and approval configuration. Precompiled subagents retain
  their own graph. Distinct owner scopes are required even when public tool names
  are identical.
- [Deep Agents profiles](https://docs.langchain.com/oss/python/deepagents/profiles)
  can remove injected tools, change middleware, or disable the default
  general-purpose subagent. Unqualified claims that a harness always provides a
  particular tool require a tested version and configuration envelope.
- [Deep Agents backends](https://docs.langchain.com/oss/python/deepagents/backends)
  distinguish thread state, host files, durable stores, shell execution, and
  composite path routing. Names containing `sandbox` do not establish isolation.

These are source interpretation constraints, not claims that all listed patterns
are implemented by ASM. The release's compatibility matrix and measured tests
define the supported subset.

## Rc2 regression on the frozen labels

The final installed `0.3.0rc2` wheel reproduced **12 correct, 0 wrong, and
3 unknown** claims on the same selected project and unchanged oracle. The
blocking self-comparison remains unknown with exit 3. This was a regression
check, not a newly selected holdout or an additional independent application.
The [rc2 record](validation/heldout-rc2/result.json) preserves the measured report.

## Rc3 regression on the frozen labels

The installed `0.3.0rc3` wheel retains **12 correct, 0 wrong and 3 unknown**
claims, the same formula and graph fingerprint, and blocking exit 3. It adds
explicit uncertainty for each native action's unmodeled return-routing channel.
The source and labels remain unchanged. The
[rc3 record](validation/heldout-rc3/result.json) is a regression measurement;
the [expanded public-repository report](POPULAR_PROJECT_EVALUATION.md) describes
the separate application selection that exposed the routing-completeness defect.
