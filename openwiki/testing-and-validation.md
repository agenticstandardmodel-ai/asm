---
type: reference
title: Test Suite Organization and Validation
description: How tests/test_*.py map to asm's modules, what each tests/fixtures/*.py sample is designed to exercise, and the minimal pytest commands for common change areas.
tags: [testing, validation, pytest, fixtures]
---

# Test Suite Organization and Validation

`pyproject.toml` configures `testpaths = ["tests"]`; the dev extra
(`pip install -e ".[dev]"`) installs `pytest>=7.0`. The full suite runs with
`pytest -q` and is fast (no network, no framework installs — extraction is
purely AST-based, see [Extraction Pipeline Overview](extraction/overview.md)).

## Test-file-to-module map

| Test file | Exercises |
|---|---|
| `tests/test_elements.py` | [`asm.elements`](core-model/elements.md) — inventory shape/lookup |
| `tests/test_formula_notation.py` | [`asm.formula`](core-model/formula.md) — notation rendering against the paper's pattern catalog |
| `tests/test_graph.py` | [`asm.graph`](core-model/graph.md) — node/edge counts, gated/contained attributes, delegation edges, export smoke tests |
| `tests/test_requirements.py` | [`asm.requirements`](governance/requirements-and-drift.md) — `NoCoupling`/`Gate`/`Contained`/`diff()` in isolation |
| `tests/test_classify.py` | [`asm.extraction.classify`](extraction/classification.md) — baseline keyword classification |
| `tests/test_classifier_failsafe.py` | [`asm.extraction.classify`](extraction/classification.md) — fail-safe regression suite (cross-tier ordering, unclassified-never-read, unclassified-never-dropped) |
| `tests/test_generic_langchain_extraction.py` | [`LangChainToolAgentAdapter`](extraction/langchain-adapter.md), older `create_react_agent` path end-to-end |
| `tests/test_create_agent_extraction.py` | [`LangChainToolAgentAdapter`](extraction/langchain-adapter.md), current LangChain 1.x `create_agent` path end-to-end |
| `tests/test_deepagents_no_sandbox.py` | [`DeepAgentsAdapter`](extraction/deepagents-adapter.md), uncontained-FS/no-delegation path |
| `tests/test_vacation_extraction.py` | [`DeepAgentsAdapter`](extraction/deepagents-adapter.md), full worked example (paper Figure 12): formulas, delegation, gates, containment, declared-vs-effective drift |
| `tests/test_cli.py` | [`asm.cli`](cli.md) — every output format, subcommands, --fail-on-drift exit-code contract, NEEDS REVIEW reporting |

## Fixture-to-test map (`tests/fixtures/*.py`)

Fixtures are realistic (or, for the vacation example, literal) Python agent
source samples, each designed to exercise a specific extraction path:

| Fixture | Used by | Exercises |
|---|---|---|
| `vacation_agent.py` | `test_vacation_extraction.py`, `examples/extract_vacation.py` | Full Deep Agents construction: sandboxed backend, `subagents=`, `interrupt_on` gates, main + 2 sub-agent composites, delegation |
| `deepagent_no_sandbox.py` | `test_deepagents_no_sandbox.py` | Deep Agents with no `backend=` and no `subagents=`: uncontained FS couplings, no execute tool, no delegation |
| `react_search_agent.py` | `test_generic_langchain_extraction.py` | Plain `create_react_agent(...)` with unambiguous read/write tools — baseline generic-adapter path |
| `create_agent_support.py` | `test_create_agent_extraction.py` | Current LangChain 1.x `langchain.agents.create_agent(...)` constructor with read/write tools — modern generic-adapter path, compared against `create_react_agent` for identity equivalence |
| `mutating_tools_agent.py` | `test_classifier_failsafe.py`, `test_cli.py` | Three tool names that understate their effect (`update_search_index`, `delete_cached_query`, `frobnicate_widget`) — the fail-safe classification regression fixture, run through `create_react_agent` (i.e. the generic adapter) end-to-end |

## Minimal validation by change area

| If you changed... | Run |
|---|---|
| `asm/elements.py` | `pytest -q tests/test_elements.py` |
| `asm/formula.py` | `pytest -q tests/test_formula_notation.py` |
| `asm/boundary.py`, `asm/identity.py` | `pytest -q tests/test_vacation_extraction.py -k "delegation or boundary"` |
| `asm/graph.py` | `pytest -q tests/test_graph.py` |
| `asm/requirements.py` | `pytest -q tests/test_requirements.py` |
| `asm/extraction/classify.py` | `pytest -q tests/test_classify.py tests/test_classifier_failsafe.py` |
| `asm/extraction/adapters/deepagents.py` | `pytest -q tests/test_vacation_extraction.py tests/test_deepagents_no_sandbox.py` |
| `asm/extraction/adapters/langchain_generic.py` | `pytest -q tests/test_generic_langchain_extraction.py tests/test_create_agent_extraction.py` |
| `asm/render/dot.py`, `asm/render/mermaid.py` | `pytest -q tests/test_graph.py -k export_formats` |
| `asm/cli.py` | `pytest -q tests/test_cli.py` (comprehensive CLI test coverage — see [CLI](cli.md#focused-tests)) |
| any cross-cutting change (new element, notation change, classification rule change) | `pytest -q` (full suite — these changes ripple through formula notation, graph attributes, and every extraction fixture) |

## Related pages

See [quickstart.md](quickstart.md) for the same information routed by
engineering intent rather than by file, plus links to every conceptual page.
