# Framework compatibility and evidence scope

ASM's current release targets Python applications in the LangChain family.
Support is defined by recognized patterns, tested versions, and the evidence in a
particular report. It is not a claim that every application using one of these
frameworks can be completely inferred from Python source.

The [expanded public-application evaluation](POPULAR_PROJECT_EVALUATION.md)
measures actual entries in four additional framework applications and a fifth
custom-orchestration challenge. It found partial Open Deep Research topology and
unresolved current Open SWE, DeerFlow and GPT Researcher construction. These
results constrain application-support claims even though the protocol pilot
below passes. Rc3 preserves those unknowns and corrects a separate native-route
completeness defect found during review.

## Independent installed-framework protocol pilot

The optional [`run_framework_pilot.py`](../tests/run_framework_pilot.py) executes
real, installed framework packages with a scripted local `BaseChatModel`, fresh
in-memory checkpoints, a small local caller acting as the approval host, and
separate temporary application-record files. Socket connections are disabled
before running any agent. No model credentials, hosted model calls, or external
writes are needed. The caller checks the presented action, returns a decision
through the same thread, verifies the resumed tool-call correlation, and reads
the exact sink independently of the tool's success message.

The following **eight protocol scenarios passed on December 13, 2026**:

| Framework | Exact installed version | Tested construction | Observed outcomes |
| --- | --- | --- | --- |
| LangChain | 1.6.0 | `create_agent`, literal `HumanInTheLoopMiddleware`, `InMemorySaver` | Approve writes; reject does not write; removing the write leaves the record absent after approval |
| LangGraph | 1.3.3 | `StateGraph`, named approval/write nodes, `interrupt`, `Command`, `InMemorySaver` | Approve writes; reject does not write |
| Deep Agents | 0.7.49 | `create_deep_agent`, explicit domain tool, literal `interrupt_on`, `InMemorySaver` | Approve writes; reject does not write; removing the write leaves the record absent after approval |

The common installed dependencies are `langchain-core==1.9.4` and
`langgraph-checkpoint==4.3.2`. The requirements file pins this exact framework
envelope. It is not a complete lockfile for every transitive dependency. The pilot
rejects a different framework version rather than quietly treating it as tested.
The [recorded protocol results](validation/framework-pilot.json) preserve the
eight scenarios from the final script rerun.

Run from the repository root:

```bash
python -m venv .venv-framework
.venv-framework/bin/python -m pip install -r tests/framework-pilot-requirements.txt
.venv-framework/bin/python tests/run_framework_pilot.py --output framework-pilot.json
```

On Windows, use `.venv-framework\Scripts\python` instead. Framework dependencies
are optional and are not needed for ASM's source analysis or normal regression
suite.

This pilot checks the framework approval protocol. It is separate from ASM's
static extraction tests, the F00-F05 evidence-import controls, and the
[independent held-out application evaluation](heldout-evaluation.md). Its JSON is
a protocol test result, not an inventory or controlled-test evidence bundle for
an arbitrary application. It cannot be attached to another build to claim that
build passed an approval check.

## Interpretation boundaries

| Pattern | Admissible static claim | Remaining evidence requirement |
| --- | --- | --- |
| Recognized constructor at a configured entry | The selected source declares that constructor | Loaded deployment and effective runtime inventory |
| Literal tool registration with resolved public name | A tool is registered in the analyzed source scope | Runtime tool loading or invocation |
| Literal unconditional interrupt map | A named gate is configured | Host presentation, matched response, and sink ordering |
| Native graph nodes and literal routes | Declared topology under the recognized builder pattern | Runtime `Send`, `Command`, or conditional paths outside that pattern |
| Declared Deep Agents subagent | Named delegation and resolved declaration fields | Dynamic subagents, profile changes, and compiled runnable internals unless resolved |
| Recognized backend constructor | The declared backend kind | Effective permissions, target visibility, host isolation, and observed writes |

An unsupported pattern must produce an unknown or a diagnostic, not an invented
negative fact. A configured gate is not evidence that a host can present it or
that an approved operation writes the intended record. A static write call is
evidence that source may perform a write; a named scenario's independent sink
read supplies observed outcome evidence.

## Framework changes the analyzer must account for

The pinned LangChain 1.6.0 middleware accepts Boolean tool policies or a dictionary
with a nonempty `allowed_decisions` value. Empty dictionaries are invalid. A
`when` predicate makes the pause conditional and runs again on resume. The
default mode in that pinned package is batched, so corresponding decisions must
retain request ordering. See the official
[human-in-the-loop documentation](https://docs.langchain.com/oss/python/langchain/human-in-the-loop).

Deep Agents 0.7.49 allows declarative subagents to replace inherited tool lists and
approval maps. Compiled subagents retain their own approval configuration.
Profiles can remove tools and disable the default general-purpose subagent.
Filesystem permission configuration can also generate approval rules. Unknown
profiles, middleware, permissions, or dynamic backend construction prevent a
complete effective-tool or approval claim. These behaviors were checked against
the installed package's `graph.py` and official
[subagent](https://docs.langchain.com/oss/python/deepagents/subagents),
[profile](https://docs.langchain.com/oss/python/deepagents/profiles), and
[backend](https://docs.langchain.com/oss/python/deepagents/backends) documentation.

The pilot does not test every backend, profile, middleware, conditional approval
function, or framework release. Promote an additional compatibility row only
after a dedicated fixture and its negative controls pass against an installed
version. A passing protocol pilot alone does not widen the static analyzer's
supported-pattern matrix.
