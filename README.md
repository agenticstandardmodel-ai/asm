# asm — Agentic Structural Model

`asm` extracts **structural identity** — a framework-independent formula
and graph describing an agent's architecture — from agent implementation
code. It implements the representation proposed in:

> Andrew Hinton, PhD. *A Periodic Table for Agentic Systems: Structural
> Identity as a Foundation for Functional Prediction.* August 2026. [Read the paper](https://agenticstandardmodel.ai/paper/).

Structural identity is not authority, not provenance, and not a bill of
materials. It's the architectural elements, couplings, containment, gates,
and boundary surfaces that are actually **reachable in a resolved
deployment** — derived from the construction itself rather than accepted
from a description of it. A `declared` identity is what a developer's
tool list says an agent can do; an `effective` identity is what the
resolved deployment (harness, middleware, backend, permissions) actually
makes reachable. The two can disagree, and `asm` is built specifically to
make that disagreement checkable.

```
main-agent:    E_s-(G_c·W_m·W_s·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(W_t+D_b)·(C_t+E_x))
flights-agent: E_s-(G_c·W_m·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(R_t+E_x)·(W_t+E_x)[gated])
```

These are the library’s compact formulas for the Deep Agents vacation planner
in Section 6 of the paper. The extractor reports input and delegation
separately. The paper also annotates motifs beyond the current extractor.

## Install

Install the v0.1.0 wheel from the [GitHub release](https://github.com/agenticstandardmodel-ai/asm/releases/tag/v0.1.0).

```bash
python -m pip install "https://github.com/agenticstandardmodel-ai/asm/releases/download/v0.1.0/agentic_structural_model-0.1.0-py3-none-any.whl"
asm --help
```

The distribution is `agentic-structural-model`. It provides the `asm` Python
package and command. It requires Python 3.10 or later and NetworkX. The
release also includes a source distribution with the examples and test fixtures.

## Quickstart

```python
from asm.extraction import extract, extract_declared
from asm import requirements as req

effective = extract("my_agent.py")     # resolved deployment closure
declared  = extract_declared("my_agent.py")  # tool lists only

print(effective.summary())

for report in req.diff(declared, effective):
    print(report)   # flags any capability the harness adds that the
                     # declared tool list doesn't show
```

Or from the command line:

```bash
asm extract my_agent.py                    # text summary (effective)
asm extract my_agent.py --declared         # declared-only
asm extract my_agent.py --format json
asm extract my_agent.py --format mermaid > graph.mmd
asm extract my_agent.py --format dot > graph.dot
asm diff my_agent.py                       # declared-vs-effective drift report
```

See [`examples/extract_vacation.py`](examples/extract_vacation.py) for a
full walkthrough.

## What it models

* **`asm.elements`** — the paper's 20-element candidate inventory
  (`docs/ELEMENTS.md`): infrastructure (`C_e`, `F_s`, `D_b`, `E_x`),
  operations (`R_t`, `W_t`, `L_t`, `C_t`), state (`E_s`, `W_s`, `C_p`),
  retention (`S_s`, `W_m`, `E_m`, `S_m`, `P_m`), cognition (`G_c`, `E_c`,
  `P_c`), direction (`A_s`).
* **`asm.formula`** — the structural-formula AST (`Bond`, `Coupling`,
  `Containment`, `Gated`) with a renderer for the library's
  compact structural notation (`docs/NOTATION.md`).
* **`asm.boundary`** — input boundaries (`I_k→X`) and inter-agent
  delegation (`A_i --A_2--> A_j`).
* **`asm.graph`** — the same structural identity as a `networkx` graph,
  since "the graph is an implementation of the structural formula ...
  rather than a second definition of identity" (Section 3.6).
* **`asm.requirements`** — governance requirements (`NoCoupling`, `Gate`,
  `Contained`) evaluated against a derived identity, plus
  `requirements.diff()` for declared-vs-effective structural drift
  (Section 6.4).
* **`asm.extraction`** — static, AST-based extractors:
  * `DeepAgentsAdapter` — recognizes `create_deep_agent(...)` and derives
    the harness-supplied workflow state, file-system couplings, sandbox
    containment, `interrupt_on` gates, and sub-agent delegation in the
    Section 6 worked example.
  * `LangChainToolAgentAdapter` — a framework-independent fallback for any
    construction that decorates functions with `@tool` and passes them to
    an agent/executor constructor: `langchain.agents.create_agent` (current
    as of LangChain 1.x), plus the older `AgentExecutor`,
    `create_react_agent` (now formally deprecated in `create_agent`'s
    favor, but still recognized), a LangGraph supervisor, ... It also
    resolves `create_agent`'s `middleware=[HumanInTheLoopMiddleware(
    interrupt_on={...})]` into `[gated]` couplings — LangChain 1.x's own
    native human-approval-gate mechanism, using the identical
    `interrupt_on` convention `DeepAgentsAdapter` already resolves for
    DeepAgents. (Middleware that *grants* capability rather than gating
    it — e.g. `ShellToolMiddleware` effectively adding `C_e` — isn't
    resolved yet; a known, separate follow-up.)
  * New frameworks plug in by subclassing `Adapter` — see
    [`docs/EXTENDING.md`](docs/EXTENDING.md). Extraction never imports or
    executes the target framework; it reads source.
  * Operation classification **fails safe**. When a tool name carries
    evidence for more than one operation (`update_search_index` — write or
    read?) the more capable element wins; when it carries none
    (`frobnicate_widget`) the row becomes `W_t`, never `R_t`, and is never
    silently dropped. Either way it is reported under `NEEDS REVIEW` with
    its reasoning, because a library built to catch understated capability
    must not understate any itself. Explicit per-tool `rules` still win.
* **`asm.render`** — Mermaid and Graphviz DOT graph export.

## Why extraction, not annotation

The paper's central point (Sections 1, 5.6, 6.4) is that a recorded
description — a registry entry, a tool list, a system-prompt summary — is
not guaranteed to track what the deployed construction can actually
reach. Middleware can redirect a nominally read-only path to a mutating
one; a harness can grant file-system access, code execution, and
delegation that never appear in the developer's own tool list; a gate
configured in `interrupt_on` lives in a different part of the
construction than the tool body it protects. `asm.extract()` resolves the
same closure the paper calls the *deployment closure* — the agent
definition, harness, middleware, tool bindings, and backend configuration
together — rather than trusting a separate declaration about it.

```
$ asm diff tests/fixtures/vacation_agent.py
flights-agent: DRIFT DETECTED
  + added:   C_e, F_s, L_t
  declared:  E_s-(G_c·W_m·(R_t+E_x)·(W_t+E_x))
  effective: E_s-(G_c·W_m·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(R_t+E_x)·(W_t+E_x)[gated])
...
```

## Boundary between structure and function

`asm` deliberately stops where the paper stops (Section 4). It records
*that* a write coupling exists, *that* a gate is present, *that* code
execution is sandboxed — never the sensitivity of the data a coupling
touches, whether a write is reversible, or whether an operation is
terminal or propagating. Those require deployment semantics and observed
outcomes and belong to a later *functional identity* layer that this
library does not attempt.

## Development

```bash
pip install -e ".[dev]"
pytest -q
```

The test suite (`tests/`) includes: notation round-trips for every
catalog pattern in Section 5 of the paper (retrieval search, ReAct,
supervisor, model-based planning, plan-and-execute), the full
vacation-planning example with regression checks for the extracted formulas
and declared-versus-effective drift, a
sandbox-less Deep Agents variant, a generic-LangChain fixture, graph
construction/export, the requirements/diff engine, the classifier's
fail-safe contract (an ambiguous or unrecognized tool name must never
be classified as a read, nor silently dropped from the formula), and
the `asm` CLI itself (every output format, the `--fail-on-drift`
exit-code contract, and the `NEEDS REVIEW` reporting path).

CI (`.github/workflows/ci.yml`) runs the suite on every push to `master`
and every pull request, across Python 3.10–3.13.

## License

MIT — see [`LICENSE`](LICENSE).
