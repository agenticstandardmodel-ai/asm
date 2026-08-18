---
type: concept
title: DeepAgents Adapter (asm.extraction.adapters.deepagents)
description: How DeepAgentsAdapter recognizes create_deep_agent(...) and derives harness-supplied workflow state, file-system couplings, sandbox containment, interrupt_on gates, and sub-agent delegation.
tags: [extraction, deepagents, adapter, sandbox, delegation]
---

# DeepAgents Adapter (`asm.extraction.adapters.deepagents.DeepAgentsAdapter`)

`DeepAgentsAdapter` recognizes the `deepagents` harness's
`create_deep_agent(...)` construction and models the derivation worked
through in Section 6 of the paper for the vacation-planning example. It is
tried **first** in `ADAPTERS` (see [Extraction Pipeline
Overview](overview.md)) because it is the most framework-specific of the
two shipped adapters.

## `applies()`

```python
def applies(self, tree, symtab) -> bool:
    return bool(find_calls(tree, "create_deep_agent"))
```

Matches any source containing a `create_deep_agent(...)` call (bare or
`module.create_deep_agent(...)`, since `find_calls` uses `call_name`, which
resolves both `ast.Name` and `ast.Attribute` call targets).

## Harness capabilities modeled

Per the module docstring and Table 4 (capability-to-element derivation) of
the paper:

| Harness feature | Derived capability |
|---|---|
| `create_deep_agent(...)` itself | `write_todos` (task tracking) → `W_s` (workflow state) on the **top-level** composite only |
| always present | `read_file`/`ls` → `R_t+F_s`, `write_file`/`edit_file` → `W_t+F_s`, on **every** composite (main and sub-agents) |
| `backend=` recognized as a sandbox | additionally wraps the file-system couplings in a `sandbox` [`Containment`](../core-model/formula.md#node-types), and adds an `execute` tool → `L_t+C_e`, also contained |
| `backend=` not recognized as a sandbox (or absent) | file-system couplings still present (harness always provides them) but **uncontained**, and no `L_t+C_e` capability at all |
| `subagents=[...]` | one composite per sub-agent spec, plus an `A_2` [`Delegation`](../core-model/boundary-and-identity.md) from the top-level composite to each |
| `interrupt_on={...}` | a `[gated]` marker on any declared tool named as a truthy key, wherever that tool is declared |
| (implicit) | the top-level agent's own response channel → `C_t+E_x`, attached **only** to the top-level composite |

The docstring explicitly notes a divergence from the paper's prose: "each
agent" language in the surrounding table text notwithstanding, this adapter
follows Figure 12 (the authoritative rendering) and only puts `W_s` and the
outward `C_t+E_x` on the top-level composite — sub-agent results return
through the `A_2` relationship rather than a duplicated channel. Set
`DeepAgentsAdapter(workflow_state_on_subagents=True)` at construction to
follow the table wording instead.

## `extract()` walkthrough

1. Finds the (first) `create_deep_agent` call and its keyword arguments via
   `call_kwargs`.
2. **Gate names**: unless `declared_only`, resolves `kwargs["interrupt_on"]`
   through `literal_value` to `{tool_name: bool}` and keeps the truthy keys
   as `gated_tool_names`. This is skipped entirely for `declared_only`
   extraction — `interrupt_on` is harness middleware configuration, not
   part of the explicit tool declaration (Section 6.4: gate configuration
   is invisible to a review "restricted to that list").
3. **Sandbox detection**: `_detect_sandbox(kwargs.get("backend"), symtab)`
   resolves the `backend=` argument (following a bare `Name` reference
   through `symtab` if needed) to a `Call` node, then checks whether
   `"sandbox"` appears in the called function's name or in any
   attribute-call base / positional `Name` argument identifier — a
   heuristic, not a hardcoded class name, so it recognizes any
   sandbox-shaped backend constructor.
4. **Main composite**: builds `main_caps` by classifying every tool name in
   `kwargs["tools"]` via `_classify_tools` (which wraps `classify_operation`
   → `resolve_operation` and `classify_substrate` — see
   [Classification](classification.md)), then calls
   [`build_composite`](overview.md#assembling-a-composite-adapterscommonbuild_composite)
   with `workflow_state=(not declared_only)`, the sandboxed/loose FS
   coupling blocks (mutually exclusive — `_sandbox_block` vs
   `_loose_block`, both `None` when `declared_only`), `response_channel=not
   declared_only`, and `input_boundary=True`.
5. **Sub-agent composites**: for each entry in `subagents=[...]` (resolved
   through `symtab` if given as bare `Name` references to dict specs), builds
   a composite the same way but with `response_channel=False`,
   `input_boundary=False`, and adds a delegation edge from the main
   composite unless `declared_only`.

<!-- openwiki: mermaid parse failed and this diagram was converted to a text fence so it does not break rendering. Fix the diagram source and restore the mermaid fence. Parser error: Heuristic: an unescaped angle bracket inside a label breaks rendering; rephrase the label. -->
```text
flowchart TB
    CDA["create_deep_agent(...)"] --> KW["call_kwargs()"]
    KW --> Gate["interrupt_on -> gated_tool_names\n(skipped if declared_only)"]
    KW --> SB["_detect_sandbox(backend)"]
    KW --> Tools["tools=[...] -> main composite capabilities"]
    KW --> Subs["subagents=[...] -> per sub-agent spec"]
    SB --> Sandboxed{sandboxed?}
    Sandboxed -->|yes| Contained["Containment(R_t+F_s, W_t+F_s, L_t+C_e, scope=sandbox)"]
    Sandboxed -->|no| Loose["loose R_t+F_s, W_t+F_s (uncontained), no L_t+C_e"]
    Tools --> Main["main-agent Composite\nW_s + response channel + input boundary"]
    Contained --> Main
    Loose --> Main
    Subs --> SubComposites["flights-agent / hotel-agent Composites"]
    Contained --> SubComposites
    Loose --> SubComposites
    Main -. A_2 .-> SubComposites
```

## Worked example: vacation-planning fixture

Against `tests/fixtures/vacation_agent.py` (reproduced verbatim from the
paper's Supplementary Material), the **effective** identity is exactly:

```
main-agent:    E_s-(G_c·W_m·W_s·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(W_t+D_b)·(C_t+E_x))
flights-agent: E_s-(G_c·W_m·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(R_t+E_x)·(W_t+E_x)[gated])
hotel-agent:   E_s-(G_c·W_m·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(R_t+E_x)·(W_t+E_x)[gated])
```

`book_flight`/`book_hotel` are gated by `interrupt_on`; `search_flights`/
`search_hotels` are not. `save_itinerary` (a main-agent-only tool) classifies
to `W_t+D_b` (write against `itinerary_db`, a `D_b` substrate hint). The
**declared** identity for the same fixture omits `W_s`, `F_s`, `C_e`, and
`C_t` entirely on `main-agent` — none of those are recoverable from the
explicit `tools=`/`subagents=` lists alone — and has zero delegation edges
(`subagents=` is harness configuration, invisible to a declared-only
derivation). Comparing the two with
[`requirements.diff()`](../governance/requirements-and-drift.md) reproduces
the README's drift example verbatim.

The no-sandbox variant, `tests/fixtures/deepagent_no_sandbox.py` (no
`backend=`, no `subagents=`), demonstrates the uncontained path: `(R_t+F_s)`
and `(W_t+F_s)` are present but not wrapped in `⟨...⟩`, no `C_e` appears
anywhere, `W_s` is still present (the harness always supplies workflow
state regardless of sandboxing), and there are zero delegations/composites
beyond `main-agent`.

## Focused tests

* `tests/test_vacation_extraction.py` — the primary suite: composite names
  (`test_composite_names`), exact formula match against the paper's Figure
  12 for main and both sub-agents (`test_main_agent_formula_matches_paper`,
  `test_subagent_formulas_match_paper`), delegation edges
  (`test_delegation_edges`), input boundaries
  (`test_main_agent_has_input_boundary`,
  `test_subagents_have_no_direct_input_boundary`), gate resolution via the
  graph layer (`test_gates_resolved_from_interrupt_on` — exactly 2 gated
  `W_t` nodes), sandbox containment (`test_sandbox_containment_detected` —
  9 contained nodes across 3 composites × 3 couplings each), and the full
  declared-vs-effective contract
  (`test_declared_identity_omits_harness_capabilities`,
  `test_declared_identity_omits_gate`, `test_no_delegation_in_declared_identity`,
  `test_drift_report_flags_every_composite`).
* `tests/test_deepagents_no_sandbox.py` — the uncontained/no-delegation
  path described above.

## Validation

```bash
pytest -q tests/test_vacation_extraction.py tests/test_deepagents_no_sandbox.py
```

## Related pages

* [Extraction Pipeline Overview](overview.md) — the resolver/`build_composite` machinery this adapter uses.
* [Classification](classification.md) — how tool names become operation/substrate elements here.
* [Boundary and Identity](../core-model/boundary-and-identity.md) — `Delegation`/`InputBoundary` semantics.
* [Requirements and Drift](../governance/requirements-and-drift.md) — the declared-vs-effective comparison this adapter's `declared_only` contract enables.
