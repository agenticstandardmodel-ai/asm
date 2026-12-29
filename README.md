# ASM | Agentic Structural Model

**Static structural analysis for AI agents.** Read an agent's Python source, derive its architectural formula and graph, and compare its declared tool surface with the capabilities recognized in its harness configuration.

[![PyPI](https://img.shields.io/pypi/v/agentic-structural-model)](https://pypi.org/project/agentic-structural-model/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://pypi.org/project/agentic-structural-model/)
[![License MIT](https://img.shields.io/badge/license-MIT-lightgrey)](https://github.com/agenticstandardmodel-ai/asm/blob/master/LICENSE)

[Getting started](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/GETTING_STARTED.md) · [CLI](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/CLI.md) · [Python API](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/PYTHON_API.md) · [Coverage and limitations](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/LIMITATIONS.md) · [Contribute](https://github.com/agenticstandardmodel-ai/asm/blob/master/CONTRIBUTING.md)

An agent's tool list can describe read-only access while its harness also supplies filesystem writes, code execution, or delegation. ASM makes the recognized structure inspectable. It does not execute the target agent, import its framework, or call a model. No model API key is needed for analysis.

## Try the 0.3.0rc5 release candidate

The new `asm agents` command finds
supported agent definitions in a Python file and derives a formula for each.
It recognizes qualified LangChain `create_agent`, LangGraph `create_react_agent`
and standard Deep Agents `create_deep_agent` construction, including definitions
inside parameterized factories and methods. Conditional alternatives stay
separate, and literal children retain their own formulas and `A_2` delegation.
Bounded native LangGraph recognition requires a verified model/tool feedback
loop and message-state round trip. Multiple supported effects of one tool keep
their common owner, independent conditions and source witnesses.

Use Python 3.10 or later in a virtual environment. Install the candidate explicitly and point it at a Python file that defines an agent.

```bash
python -m pip install "agentic-structural-model==0.3.0rc5"
asm agents path/to/agent.py --format json
```

Replace `path/to/agent.py` with your file. To try the examples below, run them from the root of the [v0.3.0rc5 source tree](https://github.com/agenticstandardmodel-ai/asm/tree/v0.3.0rc5). The example files are included in the source distribution.

```bash
asm agents examples/agent_definitions.py
asm agents examples/agent_definitions.py --select build_writer --format mermaid
asm agents examples/configurable_agent.py --select build_agent --bindings examples/agent_config_write.json
```

ASM reads the source without executing the agent or calling a model. It preserves
a supported cognitive core when tool bindings or middleware remain unresolved.
The output distinguishes generic core formulas, additional agent-specific
structure and coverage completeness. A nonempty formula alone is not a claim
that ASM has recovered all of an agent's capabilities.

The 20-element inventory remains provisional. The formula AST now represents
all three manuscript motif pairs explicitly; omitted annotations remain unknown.
Supported scalar and tuple-returned closures resolve without running factories.
Structural comparison ignores provenance names and independent declaration order,
but incomplete coverage prevents a full equivalence claim. See the
[conformance matrix](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/THEORY_CONFORMANCE.md).

Managed Deep Agents contracts, arbitrary dynamic factories, model-selected harness
profiles, native late-bound delegation and automatic propagation/reversal
derivation still require more coverage. Read the
[current milestone results](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/AGENT_FORMULA_MILESTONE.md),
[preserved rc4 measurements](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/AGENT_FORMULA_EVALUATION.md) and
[command/API guide](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/AGENT_DEFINITIONS.md).

The separate `asm snapshot` and `asm compare` commands retain application-level
relationship and evidence checks. Their earlier all-unknown application-entry
results do not mean that no underlying agent formula was possible. Snapshot
fingerprints are distinct from theoretical ASM identity, and configured approval
is distinct from runtime enforcement. The [application report](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/POPULAR_PROJECT_EVALUATION.md)
preserves those measurements and the routing correction made in rc3.

The [delegated approval example](https://github.com/agenticstandardmodel-ai/asm/tree/master/examples/delegated_approval)
shows how an unchanged tool list can hide a change in who needs approval.
Compare two Deep Agents configurations with RC5, then replay the same booking
request through the supervisor and its subagent without model credentials.

The candidate retains the stable `extract` and `diff` commands. The standard install below selects the latest stable release.

[Agent definitions](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/AGENT_DEFINITIONS.md) ·
[Agent formula results](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/AGENT_FORMULA_MILESTONE.md) ·
[Application snapshots](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/APPLICATION_SNAPSHOTS.md) ·
[Engineering decisions](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/RELEASE_0_3_PLAN.md) ·
[Tested framework versions](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/framework-compatibility.md)

## Install the stable release

Use Python **3.10 or later** in a virtual environment:

```bash
python -m pip install agentic-structural-model
asm --help
```

[Get the latest release on PyPI](https://pypi.org/project/agentic-structural-model/). The distribution name is `agentic-structural-model`; the import and command are `asm`. Do not use `pip install asm`, which names a different project. The core runtime dependency is NetworkX; LangChain, Deep Agents, Graphviz, and notebook tools are not required for static extraction.

To reproduce the stable 0.2.0 examples, use `python -m pip install "agentic-structural-model==0.2.0"`. See [environment setup and troubleshooting](https://github.com/agenticstandardmodel-ai/asm/blob/master/docs/GETTING_STARTED.md#install-in-a-clean-environment).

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

ASM represents a provisional 20-element inventory, operation-substrate couplings,
containment, input boundaries, delegation and explicit structural motifs for
propagation, gating and write reversibility. Its graph is a view of that
structural identity. Representation does not establish extraction coverage or
runtime behavior: propagation and reversibility remain unexamined by source
analysis, and a configured gate is not proof of enforcement. Authority, data
sensitivity and observed consequences require separate evidence. The
[theory conformance matrix](https://github.com/agenticstandardmodel-ai/asm/blob/v0.3.0rc5/docs/THEORY_CONFORMANCE.md) records supported notation
and remaining gaps against the manuscript.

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
