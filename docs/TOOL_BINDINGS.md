# Tools returned by source factories

`asm agents` can follow a bounded local or imported Python factory that
unconditionally returns an inspectable nested callable, or a literal tuple/list
of nested callables. The analyzer reads source without importing the target
project or evaluating its factories, decorators, configuration, or tools.

This recovers **which callable is registered by which agent**. It does not
establish a complete effect inventory, model exposure, permission, invocation,
or runtime outcome. Effects remain separately classified with their own
evidence and unknowns.

## Supported binding contract

| Source construction | Result |
| --- | --- |
| Local or project-local imported synchronous factory | Follow its inspectable definition within the existing source-root and depth limits |
| Required, defaulted, positional-only, and keyword-only parameters | Bind supplied source expressions to parameters; retain unresolved values |
| Plain or import-verified LangChain `@tool` nested callable | Preserve callable definition and public tool-name handling |
| Scalar return, including a local alias | Resolve that callable with its captured scope |
| Literal tuple/list return, including an earlier container alias | Preserve member binding time and resolve exact-length flat unpacking |
| Same returned callable registered by parent and child agents | Retain distinct owner-specific registrations and a shared callable source witness |
| Captured literal or source expression | Record capture evidence; do not evaluate arbitrary expressions |
| Source-proven `Path` receiver captured by a tool | Make the receiver type available to the independent effect recognizer |

Two calls to the same factory retain separate captured scopes, even though the
source function AST is shared. Moving a factory to another local module,
renaming an import alias, or aliasing its returned callable changes provenance
without changing the supported architectural operation.

## Unknowns and rejected shapes

| Construction or uncertainty | Behavior |
| --- | --- |
| Conditional or multiple factory returns | Keep the binding unresolved; do not merge mutually exclusive tools |
| Unknown factory or returned-function decorator | Keep the binding unresolved |
| Async factory, splatted arguments, or variadic signature | Keep the binding unresolved under this contract |
| Missing/duplicate/unsupported arguments | Keep the binding unresolved |
| Starred, nested, duplicate-target, or mismatched tuple unpacking | Keep the binding unresolved |
| A captured cell rebound after the nested definition; any `nonlocal` mutation | Keep the binding unresolved |
| Callable or returned container passed through aliases to opaque initialization | Keep the binding unresolved |
| Opaque factory initialization or imported-module initialization | Record an initialization unknown; source declaration recovery is not execution validation |
| Captured task/configuration expression | Record `UNRESOLVED_CLOSURE_CONFIGURATION`; do not select web/local/hybrid capabilities from documentation or a default alone |
| External implementation called by the tool | Retain separate effect uncertainty; callable resolution does not prove its effects |

Binding metadata is attached to a resolved `tool_references` row under
`binding`. It contains the factory and function names, evidence IDs, capture
statuses, explicit unknowns, and `runtime_reachability="not_assessed"`.
The evidence identifies the factory definition, call site, return, returned
callable, and supported captured bindings. Provenance identifiers are not
canonical structural identity.

## Pinned GPT Researcher case

The development case uses `assafelovic/gpt-researcher` at
`38bfe6814ef48dd9b8787b5f851a3c18236848ef`, with the existing manifest pin
unchanged. `build_agent` unpacks two values from `build_research_tools(task)`.
The returned `quick_search` callable is registered twice; `deep_research` is
registered once.

| Underlying agent | Registered reference | Callable recovery | Effect coverage |
| --- | --- | --- | --- |
| Chief Editor parent | `quick_search` | Nested callable resolved | External research implementation unresolved |
| `researcher` child | `quick_search` | Same callable source, separate owner | External research implementation unresolved |
| `researcher` child | `deep_research` | Distinct nested callable resolved | External implementation and captured `report_source` unresolved |

This is three resolved registration occurrences and two distinct callable
bindings. It is not three proven retrieval effects or a complete Deep Agents
harness inventory. The full public replay reports the remaining heuristic
effect classifications and configuration gaps separately.

Pinned source: [agent construction](https://github.com/assafelovic/gpt-researcher/blob/38bfe6814ef48dd9b8787b5f851a3c18236848ef/deep_agents/agent.py)
and [tool factory](https://github.com/assafelovic/gpt-researcher/blob/38bfe6814ef48dd9b8787b5f851a3c18236848ef/deep_agents/tools.py).

Focused regression checks are in `tests/test_tool_factory_bindings.py`.
These inspect Python source and run ASM only; they do not execute the target
agent applications or make model calls.
