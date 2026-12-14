# Framework coverage and limitations

The **0.3.0rc5 candidate** provides a distinct [agent-definition path](AGENT_DEFINITIONS.md).
It enumerates import-verified standard constructors in one selected Python file,
including parameterized factories and methods. It preserves source alternatives,
supported child composition, partial formulas and unresolved references. It does
not discover every agent in a repository or establish runtime reachability.
Bounded native LangGraph model/tool feedback cores are recognized; arbitrary
custom graphs and Managed Deep Agents cores remain unresolved. Source declarations
use `kind="declared"`; heuristic capability classifications retain review
metadata, and profile-dependent defaults remain unresolved. The
[per-agent evaluation](AGENT_FORMULA_MILESTONE.md) reports formula content and
completeness separately.

The `extract` and `diff` limitations below describe the legacy path, which is
retained unchanged. The 0.3 candidate's new configured-application path has its
own [snapshot guide](APPLICATION_SNAPSHOTS.md),
[tested pattern/version matrix](framework-compatibility.md), and
[held-out evaluation](heldout-evaluation.md). Native graph recognition and
cross-revision comparison apply to that new path, not the old commands.

This guide describes the v0.2.0 implementation. Multi-file resolution and coverage diagnostics were added in 0.2.0 (see the [changelog](../CHANGELOG.md)); v0.1.1 analyzes one file and does not report coverage. ASM is a research prototype using Python AST inspection and heuristics. It is not a sound or complete static analyzer, a runtime monitor, a permission engine, or a security certification.

## Recognized patterns

| Adapter | Recognized source | Effective additions/conventions |
| --- | --- | --- |
| `LangChainToolAgentAdapter` | A source file with a recognized constructor: `create_agent`, `AgentExecutor`, `create_react_agent`, `create_tool_calling_agent`, `create_openai_tools_agent`, `create_structured_chat_agent`, `initialize_agent`, or `create_supervisor`. Its tools may be defined in the same file or in local modules | Explicit tools, a response channel in both views, and supported `HumanInTheLoopMiddleware(interrupt_on=...)` gates in the effective view. Other middleware and a supervisor's agents are reported as unmodeled |
| `DeepAgentsAdapter` | `create_deep_agent(...)`, resolvable tool lists, and named subagent dictionary specifications | Main-agent workflow state and response channel; filesystem read/write on each modeled composite; execution and containment for a recognized sandbox backend; `interrupt_on` gates; explicit subagent delegation |

Recognition is based on syntax and names, not importing the framework or validating its installed version. These are supported patterns, not a guarantee of complete coverage for any framework release. Deep Agents is tried first, then the generic adapter. Only the first applicable adapter runs, and each supplied adapter selects a single constructor. The generic adapter does not resolve a supervisor's entire subordinate graph just because it recognizes `create_supervisor`.

The regression fixtures in `tests/fixtures/` show the supported shapes. A raw LangGraph `StateGraph`, arbitrary framework, or mixed multi-agent module needs additional adapter work or independent modeling.

## Multi-file projects and incomplete analysis

Starting from the entry file, tool references are resolved through these forms.

- `@tool` functions (including `@tool("public_name")`) and plain functions in the same file
- direct absolute and relative imports, aliases (`import x as y`, `from m import f as g`), `import pkg` followed by `pkg.tool`, and re-exports through `__init__.py`
- literal lists and tuples, in the entry file or imported, including `*LIST` unpacking and `LIST_A + LIST_B`, in source order

Resolution reads and parses files under the project source root. It never imports or executes them, installs their dependencies, or calls `importlib` or `find_spec`. The root defaults to the entry file's directory, or, when that directory is a regular package, the directory above the outermost enclosing package. Set it with `--root` or `root=`. Paths are compared after resolving symlinks, so a link that points outside the root is treated as outside it. Traversal is bounded by depth (32 steps) and file count (64 files).

Each tool keeps three identities apart, namely the Python binding at the call site, the function definition, and the public tool name the model sees. The formula and approval keys use the public name, so moving a tool to another file or importing it under an alias changes only the locations recorded in `metadata.tools` (`definition`, `reference`, and `call_site`).

When a reference cannot be resolved, the tools ASM did resolve stay in the formula and the gap is recorded as a diagnostic with a reason and `file:line`. Unresolved cases include a missing module, a third-party import, an import cycle, an ambiguous module location, an out-of-root path, a factory or class-instance call, a dynamic `*` expression, a `**kwargs` spread, a non-literal approval policy, and a sub-agent spec that is not a literal dictionary. Unmodeled cases include middleware other than `HumanInTheLoopMiddleware` and a supervisor's agents. Raw source text with no file path stays in single-file mode and reports imported names as unresolved.

Any diagnostic makes the identity incomplete. `diff` then prints `no drift found in the analyzed portion`, requirement results are marked as covering the analyzed portion only, and `--fail-on-incomplete` exits 3. Dynamic registries, environment-dependent tool inventories, nested workflow reachability, and runtime approval enforcement are out of scope for this release.

## Middleware can grant capabilities that ASM misses

The generic adapter recognizes **`HumanInTheLoopMiddleware` approval gates only**. It does not expand capability-granting middleware such as **`ShellToolMiddleware`** or **`FilesystemFileSearchMiddleware`**, nor arbitrary custom middleware. A derived formula can omit shell execution or filesystem access supplied this way. Each such middleware entry is reported as an unmodeled diagnostic in the effective view, so the result is marked incomplete and `diff` does not print a bare `no drift`.

The gate resolver handles literal `interrupt_on` mappings, simple variable references, and mappings imported from local modules. `True` and non-empty literal configuration dictionaries are treated as gated. A dynamic or conditional value is reported as unresolved and is never shown as a gate. Recognizing a gate does not verify checkpointing, approval handling, or runtime enforcement.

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

The model does not establish data sensitivity, authority, provenance verification,
observed consequences, or a bill of materials. Section 4's propagation, gating
and write-reversibility motifs are structural and now have explicit
[`Motifs` notation](NOTATION.md#coupling-motifs), graph attributes and renderers.
Source analysis does not automatically derive propagation or reversibility.
Omitted annotations remain unexamined, and a configured gate does not establish
runtime enforcement. The [conformance matrix](THEORY_CONFORMANCE.md) distinguishes
representation support from extraction evidence and unresolved theory questions.

Report a discrepancy with minimal source, ASM/framework versions, expected structure with reasoning, and actual output including diagnostics. See [contribution guidance](../CONTRIBUTING.md).
