# ASM | Agentic Structural Model

**Static structural analysis for AI agents.** Read an agent's Python source, derive its architectural formula and graph, and compare its declared tool surface with the capabilities recognized in its harness configuration.

[![PyPI](https://img.shields.io/pypi/v/agentic-structural-model)](https://pypi.org/project/agentic-structural-model/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://pypi.org/project/agentic-structural-model/)
[![License MIT](https://img.shields.io/badge/license-MIT-lightgrey)](https://github.com/agenticstandardmodel-ai/asm/blob/master/LICENSE)

[Getting started](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/GETTING_STARTED.md) · [CLI](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/CLI.md) · [Python API](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/PYTHON_API.md) · [Coverage and limitations](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/LIMITATIONS.md) · [Contribute](https://github.com/agenticstandardmodel-ai/asm/blob/master/CONTRIBUTING.md)

An agent's tool list can describe read-only access while its harness also supplies filesystem writes, code execution, or delegation. ASM makes the recognized structure inspectable. It does not execute the target agent, import its framework, or call a model. No model API key is needed for analysis.

## Next release: application structural tests

This branch prepares **0.3.0rc3**. Its new `asm snapshot` and `asm compare`
commands analyze explicitly configured applications across **LangChain,
LangGraph, and Deep Agents**. They compare a versioned graph of tools, approval
rules, delegation, routing, backends, and named state targets. The formula remains
the readable summary; graph relationships can change even when it does not.

The application graph fingerprint is distinct from ASM's theoretical structural
identity. Snapshot drawings reuse the original 20 elements, formulas and boundary
notation through `asm snapshot --format mermaid` or `--format dot`; their coverage
diagnostics identify the parts that remain unresolved.

Source facts, deployment inventory, and controlled-test observations remain
separate. Required missing or mismatched evidence produces **UNKNOWN**, while a
supported contradiction produces **FAIL**. A passing gate configuration cannot
stand in for a functioning host or a successful record write.

Current application coverage is limited. The expanded public-repository test
recovers part of Open Deep Research, while the selected current Open SWE,
DeerFlow, and GPT Researcher entrypoints remain unresolved. Rc3 also fixes a
routing-completeness error found by that review. Read the
[public-application results and next coverage work](docs/POPULAR_PROJECT_EVALUATION.md)
before treating framework recognition as application support.

Try the candidate from this checkout with no framework or model key:

```bash
python -m pip install .
python examples/snapshot_demo.py
```

The demo keeps the tool and gate, removes one record write, and shows the three
independent findings. The candidate is not published to PyPI by ordinary PRs or
pushes. The published 0.2 commands below retain their behavior.

[Application snapshot guide](docs/APPLICATION_SNAPSHOTS.md) ·
[Engineering decisions](docs/RELEASE_0_3_PLAN.md) ·
[Tested framework versions](docs/framework-compatibility.md) ·
[Original-project retest and theory](docs/ORIGINAL_PROJECT_EVALUATION.md) ·
[Expanded public-repository evaluation](docs/POPULAR_PROJECT_EVALUATION.md) ·
[Held-out evaluation](docs/heldout-evaluation.md)

## Install

Use Python **3.10 or later** in a virtual environment:

```bash
python -m pip install agentic-structural-model
asm --help
```

[Get the latest release on PyPI](https://pypi.org/project/agentic-structural-model/). The distribution name is `agentic-structural-model`; the import and command are `asm`. Do not use `pip install asm`, which names a different project. The core runtime dependency is NetworkX; LangChain, Deep Agents, Graphviz, and notebook tools are not required for static extraction.

For a reproducible installation, use `python -m pip install "agentic-structural-model==0.2.0"`. See [environment setup and troubleshooting](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/GETTING_STARTED.md#install-in-a-clean-environment).

## Your first analysis

Save this as `my_agent.py`. It is an **analysis fixture**, not a program to run: the model label and service client stand in for deployment-specific configuration. ASM only reads its source.

```python
from langchain.agents import create_agent
from langchain_core.tools import tool


@tool
def search_docs(query: str) -> str:
    """Search the help center."""
    return help_center_api.search(query)


agent = create_agent(model="example-model", tools=[search_docs])
```

Run the analyzer:

```bash
asm extract my_agent.py
asm diff my_agent.py
```

Expected output:

```text
StructuralIdentity (effective) — my_agent.py
  agent: E_s-(G_c·W_m·(R_t+E_x)·(C_t+E_x))
    I_ext→E_s
agent: no drift
```

`R_t+E_x` represents reading through an external interface; `C_t+E_x` represents the response channel. The generic adapter includes the response channel in both views. `no drift` means the two derived formulas match; it does **not** establish that the agent is safe. When ASM recognizes a constructor but cannot resolve part of it, such as a tool built by a factory or an unmodeled middleware entry, the result is marked incomplete and `diff` reports `no drift found in the analyzed portion` with each gap and its `file:line`.

## See harness-supplied capabilities

Download the versioned Deep Agents fixture from the paper, then analyze it. This example uses `curl`; you can also save the [fixture directly](https://raw.githubusercontent.com/agenticstandardmodel-ai/asm/v0.1.0/tests/fixtures/vacation_agent.py).

```bash
curl -fL https://raw.githubusercontent.com/agenticstandardmodel-ai/asm/v0.1.0/tests/fixtures/vacation_agent.py -o vacation_agent.py
asm diff vacation_agent.py
```

Expected excerpt:

```text
flights-agent: DRIFT DETECTED
  + added:   C_e, F_s, L_t
  declared:  E_s-(G_c·W_m·(R_t+E_x)·(W_t+E_x))
  effective: E_s-(G_c·W_m·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(R_t+E_x)·(W_t+E_x)[gated])
```

| Feature | Declared view | Effective view |
| --- | --- | --- |
| Flight search and booking | Explicit read and write tools | Same domain tools |
| Filesystem read/write | Omitted | Added by the Deep Agents adapter |
| Code execution and containment | Omitted | Derived from the recognized sandbox backend |
| Booking approval | Omitted | Gate derived from `interrupt_on` |

The fixture is source-only: do not execute it. No sandbox, travel service, or model is contacted by these commands. A detected gate or sandbox is not proof of runtime enforcement.

## CLI and Python API

```bash
asm extract my_agent.py --declared
asm extract my_agent.py --format json
asm extract my_agent.py --format mermaid > graph.mmd
asm extract my_agent.py --format dot > graph.dot
asm diff my_agent.py --fail-on-drift
```

`asm diff` normally exits 0 even when drift is found. `--fail-on-drift` exits 2 when formulas differ. It also flags gate or containment changes even when no element symbols were added. See the [CLI reference](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/CLI.md) for diagnostics and the distinction between drift and command errors.

With `my_agent.py` saved, run this in Python:

```python
from asm.extraction import extract, extract_declared
from asm.graph import StructuralGraph
from asm.requirements import diff

identity = extract("my_agent.py")
print(identity.summary())
for report in diff(extract_declared("my_agent.py"), identity):
    print(report)
print(StructuralGraph.from_identity(identity).to_mermaid())
```

The [Python API guide](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/PYTHON_API.md) covers JSON export, review diagnostics, requirements, and an independently authored baseline. In a source checkout, `python examples/inspect_agent.py` runs a complete minimal walkthrough; `python examples/extract_vacation.py` analyzes the paper's fixture. These example files are not installed by the wheel.

## Declared versus effective

`extract_declared()` derives a same-source baseline from explicitly listed tools. `extract()` adds the capabilities and relationships recognized by the selected adapter. Neither function retrieves a registry entry or reads an agent's prose description as a declaration. To check a separate declaration, construct a `StructuralIdentity` independently and pass it to `requirements.diff()`.

In v0.2.0, `diff()` compares composite names, element sets, and rendered formula strings. It does **not** compare delegation edges, input boundaries, or metadata. Inspect those separately. Structural drift includes newly represented protection, such as an approval gate; it is not necessarily a policy violation.

## Coverage and limitations

ASM is an early research implementation, not a sound or complete static analyzer or a runtime enforcement system.

- The supplied adapters recognize selected LangChain tool-agent and Deep Agents construction patterns. Starting from one entry file, they follow local imports and literal tool lists (including `*` unpacking) under a project root by reading their source without importing it. They do not resolve arbitrary dynamic configuration such as tool registries, factories, or `**kwargs` assembly; those are reported as incomplete analysis.
- `HumanInTheLoopMiddleware` is recognized for gates. Other middleware, including **capability-granting middleware** such as `ShellToolMiddleware` and `FilesystemFileSearchMiddleware`, is **not modeled**. It is reported as unmodeled in the effective view because it can add capabilities the formula does not show.
- Classification uses names, docstrings, and source identifiers. Ambiguous or unknown operations are conservatively represented and flagged for review, but misleading names and unknown substrates can still produce incorrect results.
- Both adapters select a single constructor; Deep Agents additionally models supported named subagent specifications. Runtime tool registration, nested workflows, credentials, permissions, actual execution, and isolation guarantees require separate assessment.
- No drift, no review warning, or a passing structural requirement is not proof of safety. Check `coverage.complete` in JSON output, or use `--fail-on-incomplete`, before treating a result as covering the whole construction.

Read the [coverage guide](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/LIMITATIONS.md) before using these results in a review or pipeline.

## Model and research

ASM represents a proposed 20-element inventory, operation-substrate couplings, containment, gates, input boundaries, and delegation. Its graph is a view of that structural identity. It does not establish authority, data sensitivity, reversibility, or observed outcomes; those require deployment evidence and a later functional identity layer.

Andrew Hinton, PhD. *A Periodic Table for Agentic Systems: Structural Identity as a Foundation for Functional Prediction.* August 2026. [Paper](https://agenticstandardmodel.ai/paper/).

- [Element inventory](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/ELEMENTS.md) and [structural notation](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/NOTATION.md)
- [Interactive builder](https://agenticstandardmodel.ai/tools/) and [book](https://agenticstandardmodel.ai/book/)
- [Adapter development](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/EXTENDING.md)
- [CI usage](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/CLI.md#use-in-ci) and [documentation/release maintenance](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/PYPI_RELEASE.md)

## Contribute and validate

Independent reproductions and counterexamples are welcome. [Open an issue](https://github.com/agenticstandardmodel-ai/asm/issues) with a minimal sanitized source file, ASM and target-framework versions, the expected structure and reasoning, and actual extraction/diff output including diagnostics. Distinguish an extractor miss from a proposed change to the structural model.

For local development, clone this repository and run:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
```

[CONTRIBUTING.md](https://github.com/agenticstandardmodel-ai/asm/blob/master/CONTRIBUTING.md) explains environment setup, adapter fixtures, classification requirements, and PR validation. CI tests Python 3.10–3.13 and validates both package distributions and the installed wheel. Ordinary pushes and PRs do not publish to PyPI.

## License

MIT. See [LICENSE](https://github.com/agenticstandardmodel-ai/asm/blob/master/LICENSE).
