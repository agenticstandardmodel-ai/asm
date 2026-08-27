---
type: overview
title: asm Wiki Quickstart
description: High-level map of the asm (Agentic Structural Model) repository wiki - the structural-identity data model, extraction pipeline, graph/render layers, CLI, and governance/drift tooling, with a task-routing table to the owning pages, symbols, and tests.
tags: [quickstart, overview, navigation, structural-identity]
---

# asm Wiki Quickstart

`asm` (**Agentic Structural Model**) is a single Python library
(`pip install -e .`, console script `asm`) that statically extracts
**structural identity** — a framework-independent formula and graph
describing an AI agent's architecture — from its Python implementation
source. It implements the representation proposed in *A Periodic Table for
Agentic Systems: Structural Identity as a Foundation for Functional
Prediction* (Hinton, 2026).

The central distinction the whole library is built around: a **declared**
identity is what a developer's tool list says an agent can do; an
**effective** identity is what the *resolved deployment* (harness,
middleware, backend, permissions) actually makes reachable. `asm` derives
both and makes the difference between them checkable.

```
main-agent:    E_s-(G_c·W_m·W_s·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(W_t+D_b)·(C_t+E_x))
flights-agent: E_s-(G_c·W_m·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(R_t+E_x)·(W_t+E_x)[gated])
```

## Map of the wiki

```mermaid
flowchart TB
    subgraph CoreModel["Core Model"]
        Elements["core-model/elements.md\nasm.elements"]
        Formula["core-model/formula.md\nasm.formula"]
        Boundary["core-model/boundary-and-identity.md\nasm.boundary + asm.identity"]
        Graph["core-model/graph.md\nasm.graph"]
    end
    subgraph Extraction["Extraction"]
        ExOverview["extraction/overview.md\nresolver, ast_utils, capability"]
        Classify["extraction/classification.md\nclassify.py fail-safe contract"]
        DeepAgents["extraction/deepagents-adapter.md"]
        LangChain["extraction/langchain-adapter.md"]
        Extending["extraction/extending-adapters.md"]
    end
    subgraph Governance["Governance"]
        Requirements["governance/requirements-and-drift.md\nasm.requirements"]
    end
    subgraph RenderCLI["Render & CLI"]
        Render["render/graph-export.md\nasm.render"]
        CLI["cli.md\nasm.cli"]
    end
    Testing["testing-and-validation.md"]

    Elements --> Formula --> Boundary --> Graph
    ExOverview --> Classify
    ExOverview --> DeepAgents
    ExOverview --> LangChain
    Extending -.-> DeepAgents
    Extending -.-> LangChain
    Boundary --> ExOverview
    Graph --> Render
    Boundary --> Requirements
    ExOverview --> CLI
    Requirements --> CLI
    Render --> CLI
```

* **Core model** ([`core-model/`](core-model/elements.md)) — the data
  structures every other subsystem builds on: the fixed
  [element inventory](core-model/elements.md), the
  [structural-formula AST and notation](core-model/formula.md), how a
  formula attaches to [boundary crossings and one agent's
  identity](core-model/boundary-and-identity.md), and the
  [`networkx` graph view](core-model/graph.md) derived from it.
* **Extraction** ([`extraction/`](extraction/overview.md)) — the
  AST-based pipeline that turns Python agent source into a
  `StructuralIdentity`: the [resolver/adapter machinery](extraction/overview.md),
  the [fail-safe classification contract](extraction/classification.md),
  the two shipped adapters
  ([DeepAgents](extraction/deepagents-adapter.md),
  [generic LangChain](extraction/langchain-adapter.md)), and
  [how to add a new framework adapter](extraction/extending-adapters.md).
* **Governance** ([`governance/requirements-and-drift.md`](governance/requirements-and-drift.md)) —
  requirements evaluated against a derived identity, and the
  declared-vs-effective **drift** check that's the library's core value
  proposition.
* **Render & CLI** ([`render/graph-export.md`](render/graph-export.md),
  [`cli.md`](cli.md)) — Mermaid/DOT graph export, and the `asm extract`/
  `asm diff` command-line interface that ties everything together.
* **[Testing and validation](testing-and-validation.md)** — how the test
  suite and fixtures map to each module above, and the minimal `pytest`
  command for a given change.

## The maintained end-to-end examples

**[`examples/asm_end_to_end_demo.ipynb`](/examples/asm_end_to_end_demo.ipynb)** — a runnable Jupyter notebook that:

1. Builds a real agent with `langchain.agents.create_agent` (LangChain 1.x)
2. Renders its LangGraph execution-graph picture
3. Runs the agent for real with a scripted model (no API key needed)
4. Points `asm` at the same source file to extract structural identity
5. Renders `asm`'s graph picture (different from LangGraph's)
6. Compares declared vs. effective identity
7. Reproduces the paper's vacation-planning example where declared and effective identity *do* disagree

Run after `pip install -e ".[demo]"` (includes `langchain`, `langgraph`, `jupyter`, `graphviz`).

**[`examples/extract_vacation.py`](/examples/extract_vacation.py)** — a Python script that extracts both
the effective and declared identity for the paper's vacation-planning Deep
Agents fixture (`tests/fixtures/vacation_agent.py`), prints
`requirements.diff()` between them, and prints a Mermaid graph for the
effective identity. Run directly after installing the package:

```bash
pip install -e .
python examples/extract_vacation.py
```

The vacation fixture is the subject of the most complete test suite in the
repository (`tests/test_vacation_extraction.py`) and of the
[DeepAgents adapter deep dive](extraction/deepagents-adapter.md#worked-example-vacation-planning-fixture).

## Task-routing table

| Engineering intent | Page | Owning symbols / files | Focused test | Minimal validation |
|---|---|---|---|---|
| Add or change one of the 20 architectural elements | [core-model/elements.md](core-model/elements.md) | `asm/elements.py::Element`, `ELEMENTS`, `get()` | `tests/test_elements.py` | `pytest -q tests/test_elements.py` |
| Change how a formula renders to notation | [core-model/formula.md](core-model/formula.md) | `asm/formula.py::Bond/Coupling/Gated/Containment/Formula` | `tests/test_formula_notation.py` | `pytest -q tests/test_formula_notation.py` |
| Change input-boundary or delegation representation | [core-model/boundary-and-identity.md](core-model/boundary-and-identity.md) | `asm/boundary.py`, `asm/identity.py::Composite/StructuralIdentity` | `tests/test_vacation_extraction.py` (boundary/delegation tests) | `pytest -q tests/test_vacation_extraction.py -k "delegation or boundary"` |
| Change how the graph is built from an identity | [core-model/graph.md](core-model/graph.md) | `asm/graph.py::StructuralGraph` | `tests/test_graph.py` | `pytest -q tests/test_graph.py` |
| Add/change a governance requirement, or the drift check | [governance/requirements-and-drift.md](governance/requirements-and-drift.md) | `asm/requirements.py::NoCoupling/Gate/Contained/diff` | `tests/test_requirements.py`, `tests/test_vacation_extraction.py::test_drift_report_flags_every_composite` | `pytest -q tests/test_requirements.py` |
| Fix or extend how a tool name is classified into an operation/substrate | [extraction/classification.md](extraction/classification.md) | `asm/extraction/classify.py` | `tests/test_classify.py`, `tests/test_classifier_failsafe.py` | `pytest -q tests/test_classify.py tests/test_classifier_failsafe.py` |
| Change Deep Agents harness derivation (sandbox, gates, sub-agents) | [extraction/deepagents-adapter.md](extraction/deepagents-adapter.md) | `asm/extraction/adapters/deepagents.py::DeepAgentsAdapter` | `tests/test_vacation_extraction.py`, `tests/test_deepagents_no_sandbox.py` | `pytest -q tests/test_vacation_extraction.py tests/test_deepagents_no_sandbox.py` |
| Change the generic LangChain fallback adapter | [extraction/langchain-adapter.md](extraction/langchain-adapter.md) | `asm/extraction/adapters/langchain_generic.py::LangChainToolAgentAdapter` | `tests/test_generic_langchain_extraction.py` | `pytest -q tests/test_generic_langchain_extraction.py` |
| Add support for a brand-new agent framework | [extraction/extending-adapters.md](extraction/extending-adapters.md) | `asm/extraction/adapters/base.py::Adapter`, `asm/extraction/resolver.py::ADAPTERS` | new `tests/test_<framework>_extraction.py` + `tests/fixtures/<name>.py` | `pytest -q tests/test_<your_new_fixture>_extraction.py` |
| Change Mermaid/DOT graph export appearance | [render/graph-export.md](render/graph-export.md) | `asm/render/mermaid.py`, `asm/render/dot.py` | `tests/test_graph.py::test_export_formats_are_nonempty` | `pytest -q tests/test_graph.py -k export_formats` |
| Change CLI commands, flags, or output format | [cli.md](cli.md) | `asm/cli.py::build_parser/_cmd_extract/_cmd_diff` | `tests/test_cli.py` (comprehensive coverage) | `pytest -q tests/test_cli.py` |
| Understand what structural identity deliberately excludes | [core-model/formula.md § Scope boundary](core-model/formula.md#scope-boundary-structural-vs-functional-identity) | — | — | — |

## Key invariants to know before changing anything

* **Fail-safe classification.** An unrecognized tool name must never become
  a read coupling and must never silently vanish from a formula — see
  [Classification](extraction/classification.md) and the regression suite
  in `tests/test_classifier_failsafe.py`.
* **Declared vs. effective.** Every extraction adapter's `declared_only`
  flag must omit anything the harness implicitly supplies — see
  [Extraction Pipeline Overview](extraction/overview.md) and
  [Requirements and Drift](governance/requirements-and-drift.md).
* **Structure, not function.** `asm` records *that* a coupling/gate/
  containment exists, never data sensitivity, write-reversibility, or
  terminal-vs-propagating effect — see the
  [scope-boundary section of core-model/formula.md](core-model/formula.md#scope-boundary-structural-vs-functional-identity).

## Backlog

No components were deferred out of scope during this initialization —
the repository is a small, fully-covered single Python package.
