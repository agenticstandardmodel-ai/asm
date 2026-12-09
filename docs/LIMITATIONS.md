# Framework coverage and limitations

This guide describes the shipped v0.1.1 implementation. ASM is a research prototype using Python AST inspection and heuristics. It is not a sound or complete static analyzer, a runtime monitor, a permission engine, or a security certification.

## Recognized patterns

| Adapter | Recognized source | Effective additions/conventions |
| --- | --- | --- |
| `LangChainToolAgentAdapter` | A source file with a `@tool` function and a recognized constructor: `create_agent`, `AgentExecutor`, `create_react_agent`, `create_tool_calling_agent`, `create_openai_tools_agent`, `create_structured_chat_agent`, `initialize_agent`, or `create_supervisor` | Explicit tools, a response channel in both views, and supported `HumanInTheLoopMiddleware(interrupt_on=...)` gates in the effective view |
| `DeepAgentsAdapter` | `create_deep_agent(...)`, resolvable tool lists, and named subagent dictionary specifications | Main-agent workflow state and response channel; filesystem read/write on each modeled composite; execution and containment for a recognized sandbox backend; `interrupt_on` gates; explicit subagent delegation |

Recognition is based on syntax and names, not importing the framework or validating its installed version. These are supported patterns, not a guarantee of complete coverage for any framework release. Deep Agents is tried first, then the generic adapter. Only the first applicable adapter runs, and each supplied adapter selects a single constructor. The generic adapter does not resolve a supervisor's entire subordinate graph just because it recognizes `create_supervisor`.

The regression fixtures in `tests/fixtures/` show the supported shapes. A raw LangGraph `StateGraph`, arbitrary framework, or mixed multi-agent module needs additional adapter work or independent modeling. Source extraction does not traverse imports or resolve an entire repository. Literal lists and some name indirection are supported; runtime mutations, factories, aliases, environment-derived settings, and arbitrary Python evaluation are not generally resolved. Unsupported shapes can be missed without a comprehensive warning.

## Middleware can grant capabilities that ASM misses

The generic adapter recognizes **`HumanInTheLoopMiddleware` approval gates only**. It does not expand capability-granting middleware such as **`ShellToolMiddleware`** or **`FilesystemFileSearchMiddleware`**, nor arbitrary custom middleware. A derived formula can omit shell execution or filesystem access supplied this way even if it successfully recognizes the agent and prints `no drift`.

The gate resolver handles supported literal `interrupt_on` mappings and simple variable references. Truthy resolved values are treated as gated. Dynamically computed configuration can be unresolved. Recognizing a gate does not verify checkpointing, approval handling, or runtime enforcement.

This distinction matters when using a read-only or no-execution requirement: a passing result only covers capabilities represented by the adapter. Review the harness and middleware separately, or add an adapter and regression fixture before relying on the check.

## Deep Agents assumptions

The adapter models the harness behavior used in the paper's worked example. Filesystem couplings are added even without a sandbox; that path has no containment annotation or execution coupling. Sandbox detection uses constructor/identifier naming heuristics, not a backend inspection or isolation test.

Only resolvable named subagent specifications are modeled; inline, compiled, nested, default, or dynamically generated subagents may be absent. The main agent's sandbox/gating assumptions are applied to modeled subagents; distinct per-subagent backend and policy overrides are not fully resolved. The default formula puts workflow state on the main composite. `DeepAgentsAdapter(workflow_state_on_subagents=True)` can change that convention when passed through the API.

A checkpointer argument does not establish persistence, retention policy, or access control in the extracted formula. The adapter does not determine credentials, authorization scopes, actual host filesystem reachability, network reachability, or deployment-specific permissions.

## Classification and review

Operation classification uses tool names first, then weaker docstring evidence. Ambiguous names resolve toward the most capable matching operation in the implementation's ordering. Unknown operations become `W_t` with review metadata rather than silently becoming reads or disappearing. This policy covers **tools the adapter has resolved**; it cannot compensate for entirely missed tools or middleware.

A misleading recognizable name can still be classified with high confidence. Substrates are inferred from source identifiers; unknown substrates default to `E_x` and do not have an independent review-warning system. Therefore, the absence of `NEEDS REVIEW` does not prove correctness.

- Text extraction and diff write operation review diagnostics to stderr.
- JSON extraction retains them in each composite's `metadata.review` when present.
- Mermaid/DOT exports omit the diagnostics, and Python callers must inspect metadata explicitly.
- Review warnings do not independently cause a nonzero CLI exit.

Rules can be passed to lower-level classifier functions, or capabilities can be modeled by a custom adapter. The top-level `extract()` API has no `rules=` parameter. See [adapter development](EXTENDING.md).

## What the comparison covers

`requirements.diff()` matches composites by name and compares element sets and rendered formula strings. Gate, coupling, containment, and formula-order differences can cause drift even when the symbol sets match. It is not graph-isomorphism or semantic-equivalence checking.

Delegations, input boundaries, metadata, service identity, and credentials are not compared by `diff()`. A new delegation edge alone will not cause `--fail-on-drift` to fail. The [API guide](PYTHON_API.md) shows how to inspect relationships separately.

`extract_declared()` is a baseline derived from the same source's explicit tools plus adapter conventions. It is not an independently approved registry description. Supplying a separate declaration requires building a `StructuralIdentity` yourself.

## Interpreting a result

A formula says what the adapter represents, not what happened in a run. A sandbox label is not evidence of isolation. A gate is not evidence that approval was required or obtained. Requirements can pass because a relevant coupling is absent from the model; `Gate` and `Contained` also pass when there are no matching couplings at all.

The model does not encode the sensitivity of data, the reversibility or consequences of an action, authority, provenance verification, or a bill of materials. These need deployment semantics and evidence outside the current structural layer.

Report a discrepancy with minimal source, ASM/framework versions, expected structure with reasoning, and actual output including diagnostics. See [contribution guidance](../CONTRIBUTING.md).
