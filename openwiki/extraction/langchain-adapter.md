---
type: concept
title: Generic LangChain Adapter (asm.extraction.adapters.langchain_generic)
description: The framework-independent fallback adapter for @tool-decorated functions passed to any recognized LangChain-family agent/executor constructor.
tags: [extraction, langchain, adapter, fallback]
---

# Generic LangChain Adapter (`LangChainToolAgentAdapter`)

`LangChainToolAgentAdapter` is the framework-independent fallback in
`ADAPTERS` (tried **after** [`DeepAgentsAdapter`](deepagents-adapter.md) —
see [Extraction Pipeline Overview](overview.md)): it recognizes the common
LangChain pattern of `@tool`-decorated functions passed to *some*
agent/executor constructor, with no knowledge of any particular harness's
implicitly-supplied capabilities. It exists so that any LangChain-family
construction has a baseline extractor even before a dedicated adapter (like
`DeepAgentsAdapter`) is written for its specific harness — new frameworks
get their own adapter by subclassing `Adapter` rather than by extending this
one (see [Adding a New Framework Adapter](extending-adapters.md)).

## Recognized constructors

```python
AGENT_CONSTRUCTOR_NAMES = {
    # LangChain 1.x — current, non-deprecated constructor
    "create_agent",
    # Older constructors (still supported, but `create_agent` is preferred)
    "AgentExecutor", "create_react_agent", "create_tool_calling_agent",
    "create_openai_tools_agent", "create_structured_chat_agent",
    "initialize_agent", "create_supervisor",
}
```

`applies()` requires **both** at least one `@tool`-decorated function
(`find_tool_functions(tree)`) **and** a call to one of these constructors
(`_find_constructor_call`) — a plain function with a `@tool` decorator but
no recognized agent constructor call does not match, and vice versa.

**Note on LangChain 1.x:** As of LangChain 1.x and LangGraph 1.0,
`langchain.agents.create_agent` is the current, recommended constructor
(moved from `langgraph.prebuilt.create_react_agent`). The older
`create_react_agent` is formally deprecated in favor of `create_agent` but
remains recognized and supported here for real-world code that hasn't yet
migrated.

## `_resolve_tools`: finding the tool list

```python
@staticmethod
def _resolve_tools(call: ast.Call, symtab: SymbolTable) -> list:
```

Prefers an explicit `tools=` keyword argument. If absent, falls back to
positional arguments: an explicit `List`/`Tuple` literal among the
positional args wins over a bare `Name` reference, specifically so a
positional `model` argument (a bare `Name` too) isn't mistaken for the tool
list — only if no list/tuple literal is found does it fall back to the
*last* bare-`Name` positional argument. The resolved node is then passed
through `literal_value(node, symtab)`.

## `extract()` walkthrough

For every resolved tool name, classifies operation/substrate exactly the
way `DeepAgentsAdapter` does — `classify_operation` → `resolve_operation`,
`classify_substrate(*info.substrate_hints)` — and builds one `Capability`
per tool, all under a single composite named `"agent"`. Calls
[`build_composite`](overview.md#assembling-a-composite-adapterscommonbuild_composite)
with `response_channel=True` and `input_boundary=True` unconditionally (this
adapter has no `declared_only`-suppressible harness capabilities — its
declared and effective identities are structurally identical unless a
future revision teaches it to recognize framework-specific delegation
heuristically by tool name). `metadata={"framework": "langchain",
"constructor": call_name(call)}` records which constructor matched, for
inspection via `identity["agent"].metadata["constructor"]`.

## Worked example

`tests/fixtures/react_search_agent.py` — a plain `create_react_agent(...)`
call with two `@tool` functions, `search_docs` (classifies `R_t+E_x` against
the `help_center_api` substrate hint) and `update_account` (classifies
`W_t+D_b` against the `accounts_db` substrate hint):

```
agent: E_s-(G_c·W_m·(R_t+E_x)·(W_t+D_b)·(C_t+E_x))
```

(exact coupling order depends on tool declaration order in source; the
formula always starts with `E_s-(G_c·W_m·` and ends with `(C_t+E_x))`, the
response channel this adapter always adds).

## Focused tests

`tests/test_generic_langchain_extraction.py` (older `create_react_agent` path):

* `test_generic_adapter_classifies_read_and_write_tools` — confirms both
  `(R_t+E_x)` and `(W_t+D_b)` couplings appear, and the formula's fixed
  start/end shape.
* `test_generic_adapter_has_input_boundary` — `I_ext→E_s` present.
* `test_generic_adapter_metadata_records_constructor` —
  `metadata["constructor"] == "create_react_agent"`.

`tests/test_create_agent_extraction.py` (current LangChain 1.x path):

* `test_create_agent_is_recognized_and_classifies_read_and_write_tools` —
  confirms extraction works with `langchain.agents.create_agent`, producing
  the same structure as `create_react_agent`.
* `test_create_agent_has_input_boundary` — `I_ext→E_s` present.
* `test_create_agent_metadata_records_constructor` — `metadata["constructor"]
  == "create_agent"`.
* `test_create_agent_and_create_react_agent_extract_identically` — both
  constructors produce identical structural identity for the same tool set.

The [mutating-tools fail-safe fixture](classification.md#focused-tests)
(`tests/fixtures/mutating_tools_agent.py`) also runs through this adapter
end-to-end (it uses `create_react_agent`), which is how
`tests/test_classifier_failsafe.py::test_mutating_fixture_extracts_no_read_couplings`
verifies the fail-safe classification contract at the full-extraction level,
not just the unit-classification level.

## Validation

```bash
pytest -q tests/test_generic_langchain_extraction.py
pytest -q tests/test_create_agent_extraction.py
pytest -q tests/test_classifier_failsafe.py -k mutating_fixture
```

## Related pages

* [Extraction Pipeline Overview](overview.md) — shared resolver/`build_composite` machinery.
* [Classification](classification.md) — the fail-safe classification this adapter relies on.
* [DeepAgents Adapter](deepagents-adapter.md) — contrast: a harness-aware adapter with real declared-vs-effective divergence.
