# Native LangGraph agent definitions

`asm agents` recognizes a bounded class of underlying agents assembled with
LangGraph's native graph API. A `StateGraph` declaration alone does not
establish an agent. A workflow may contain utility model calls, formatting
steps, or an already compiled child without itself introducing a new cognitive
agent. Those cases remain outside the recognition contract below.

## Recognition contract

The implementation in `asm/native.py` requires all of the following source
witnesses before it emits a native agent formula.

| Requirement | Accepted evidence | What the evidence does not establish |
| --- | --- | --- |
| Graph construction | An import-verified `langgraph.graph.StateGraph` or `langgraph.graph.state.StateGraph`, followed by a definite `compile` reference to that object | A graph's name, runtime execution, successful compilation, or a deployed agent instance |
| Cognitive core | A direct `invoke`/`ainvoke` on an import-verified chat model with a resolved `bind_tools` chain | A callable named `llm`, a generic runnable, an arbitrary model factory, or a standalone model call |
| Working context | The model input reads a state field, and a returned dictionary or actual `Command(update=...)` places that invocation's response back into the same field | Persistence across sessions, checkpoints being stored, or every runtime path preserving history |
| Tool feedback | A registered handler processes that message field's tool calls, and supported graph routes connect model to handler and handler back to model | A route annotation alone, an unreturned `Command`, or a decision observed at runtime |
| Ownership boundary | One cognitive node in the supported feedback component | A one-agent-per-node rule or an automatic agent label on the whole application |

The verified model contracts currently include `init_chat_model`,
`ChatOpenAI`/`AzureChatOpenAI`, `ChatAnthropic`, and `ChatBedrockConverse` at
the exact import locations listed in the implementation. Import aliases and
local source aliases are supported. An imported symbol shadowed by local
code does not inherit that external framework contract. `with_config` and
`with_retry` preserve a supported model chain; arbitrary wrappers and model
fallbacks do not establish one.

Supported routes are literal `add_edge`, `set_entry_point`,
`set_finish_point`, explicit `add_conditional_edges` path maps, and actual
returned `langgraph.types.Command(goto=...)` values with literal destinations.
For a supported local routing function whose returns are all literal, unused
path-map entries cannot invent a feedback path. Known dead branches, statements
after a terminal statement, and empty literal iteration bodies are excluded.
Routing conditions still appear as declared source conditions. Feasibility and
runtime reachability are not assessed.

State updates follow the effective dictionary value: the last duplicate key
wins, and an unresolved dictionary spread cannot preserve an earlier value as
proof of the model round trip. A conditional expression with a known truth value
contributes only its selected branch. Graph operations are ordered by their
complete source positions, so a semicolon-separated edge before compilation
has the same meaning as an edge on the preceding line; an edge after compilation
does not help prove the compiled feedback path.

## Callable ownership and effects

A tool schema shown to a model is not automatically an executable callable
owned by that model's agent. The native recognizer separately checks the
execution side before forwarding callable bindings to the shared effect
extractor.

| Dispatcher | Executable ownership support |
| --- | --- |
| Import-verified `ToolNode` | Its literal callable inventory must match the model's bound inventory, and its message key must match the model's state field. The default is `messages`; another field requires an explicit matching `messages_key` |
| Custom literal name map | A map shaped like `{tool.name: tool for tool in TOOLS}`, indexed by a tool-call name from the same message state field, followed by `invoke`/`ainvoke` |
| Runtime tools, schemas handled manually, custom registries, or other dispatch | Keep the model binding and its source evidence; mark executable inventory unresolved |

Literal inventory order is not ownership. Tool and graph variable renaming,
import aliases, and source-file moves preserve the supported formula. Visible
inventory mutations, mismatched model/executor lists, graph escapes,
model/callable monkeypatches, and unresolved multiple cognitive owners prevent
the corresponding positive ownership or recognition claim.

This mutation check includes the dispatch map and the exposed callable objects,
not only their original list. Replacing a map entry or a callable's `invoke`
method leaves the known cognitive feedback core partial but removes the
unsupported ownership/effect claim. The mutation location is retained as a
source witness alongside `NATIVE_TOOL_DISPATCH_OR_CALLABLE_MAY_BE_MUTATED`.

When callable ownership resolves, the ordinary agent effect extractor supplies
the effect records. Several effects can belong to one callable. A callable
with no supported external effect does not gain a write merely because its
name contains `delete`, `save`, or `write`.

## Evidence and uncertainty

Each native definition remains `kind="declared"` with
`runtime_reachability="not_assessed"`. Its `native_graph` metadata includes
the cognitive node, handler nodes, model import contract, message-state field,
supported routes, model-tool references, dispatch status, and source witnesses.
Evidence records use root-relative source locations and the full file's SHA-256.
The graph-definition response interface is represented separately from any
claim that the deployment exposes an external service.

Native formulas use the same `E_s`, `G_c`, and `W_m` core as standard agent
constructors. Graph class names do not automatically add workflow state,
planning, checkpoint, or action-selection elements. No new element was needed
for these cases; the existing twenty-element inventory remains provisional.

Custom `interrupt()` calls and graph compilation breakpoints are retained as
approval candidates with their exact source witnesses. They do not produce a
`[gated]` annotation: proving that an interruption governs a particular tool
effect requires a separate control-flow/enforcement contract. A supplied
checkpointer is likewise a configuration reference rather than proof of
durable checkpoint behavior.

Calls to another compiled graph are recorded as delegation candidates. This
increment does not construct `A_2` relationships from those candidates. In
particular, a function's reference to a graph assigned later in the module is
marked `unresolved_late_binding`, preserving the limitation of the source
binding analysis instead of treating a later definition as an invocation-time
fact.

## Pinned public development cases

These are the existing manifest's pinned development cases, not new held-out
repositories. The source inspection runs no target application Python and
makes no model calls. Complete replay outputs and aggregate tables live in
the milestone evaluation report.

| Source scope | Prior formulas | Native result in this increment | Remaining uncertainty |
| --- | ---: | --- | --- |
| kagent `hitl_tools/agent.py` at `872e745269ff53717c0811b9cb9b19b9dc469a2f` | 0 | One model/tool feedback agent; model inventory matches the custom literal tool dispatcher | Custom approval enforcement, checkpoint persistence, runtime routing, and incompletely modeled tool expressions. The demonstrative `delete_file` body supplies no filesystem-write witness |
| Open Deep Research `deep_researcher.py` at `1b7d2e80db9faa586165c60e09096dbbfd483a64` | 0 | Two underlying native agents: supervisor and researcher | Supervisor manual schema dispatch, researcher configuration/MCP tool inventory, and late-bound supervisor-to-researcher delegation. These remain partial core formulas |
| Open Deep Research outer workflow in the same source | 0 | No additional native agent formula | The outer workflow is not promoted to a cognitive agent by its utility model calls or child graph registration |
| GPT Researcher native Chief Editor at `38bfe6814ef48dd9b8787b5f851a3c18236848ef` | 0 | No supported native formula | Method-based cognition/composition does not satisfy this direct model-binding contract; absence of a formula is unresolved coverage |

## Focused verification

`tests/test_native_agents.py` checks positive model/state/tool feedback,
ordinary-workflow and utility-call negatives, discarded model outputs,
misleading imports, dead branches, graph/model mutations and escapes,
callable mutation, tool ownership mismatch, custom dispatch, source aliases
and moves, factory configuration selection, graph breakpoints, independent
standard/native definitions, and multiple-core abstention.
`tests/test_native_audit.py` independently checks message-channel mismatch,
effective dictionary updates, dead conditional values, map/callable mutation,
and same-line compilation ordering, with positive controls for each supported
case.

Known unsupported cases include arbitrary model factories, method-based model
resolution, inferred conditional destinations without a supported explicit
map, `Send` routing, `Command.PARENT`, dynamically mutated topology, arbitrary
middleware, runtime-discovered tools, full subgraph delegation, and complete
control-flow feasibility. Unknowns are visible diagnostic records and cannot
satisfy an absence or completeness claim.
