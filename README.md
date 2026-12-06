# ASM | Agentic Structural Model

**Static structural analysis for AI agents.**

[![Release v0.1.0](https://img.shields.io/badge/release-v0.1.0-blue)](https://github.com/agenticstandardmodel-ai/asm/releases/tag/v0.1.0)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)](https://github.com/agenticstandardmodel-ai/asm/releases/tag/v0.1.0)
[![License MIT](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE)

[Try the interactive builder](https://agenticstandardmodel.ai/tools/) · [Read the paper](https://agenticstandardmodel.ai/paper/) · [Install](#install) · [Extend ASM](docs/EXTENDING.md) · [Report a counterexample](https://github.com/agenticstandardmodel-ai/asm/issues)

An agent's tool list may suggest that it can only read data, while its harness also gives it the ability to write files, execute code, or delegate work. How do we characterize the architecture that the construction actually makes possible?

ASM extracts **structural identity**, a framework-independent formula and graph describing an agent's architectural elements and relationships. It compares the explicitly declared tool surface with the effective structure derived from supported harness and configuration patterns.

The initial release supports LangChain tool-based agent constructions and Deep Agents. Extraction is static: no agent execution, model API keys, or installation of the target agent framework is required.

## Try ASM in 60 seconds

With Python 3.10+ and Git installed, reproduce the Deep Agents vacation-planning example from the paper. Run these commands in a clean Python environment:

```bash
git clone --branch v0.1.0 --depth 1 https://github.com/agenticstandardmodel-ai/asm.git
cd asm
python -m pip install .
asm diff tests/fixtures/vacation_agent.py
```

This analyzes the [example's Python source](tests/fixtures/vacation_agent.py); it does not run the agent or contact the services referenced by the fixture.

Expected output (excerpt):

```text
flights-agent: DRIFT DETECTED
  + added:   C_e, F_s, L_t
  declared:  E_s-(G_c·W_m·(R_t+E_x)·(W_t+E_x))
  effective: E_s-(G_c·W_m·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(R_t+E_x)·(W_t+E_x)[gated])
```

The flight-booking subagent explicitly registers two domain tools: flight search and booking. The derived effective identity includes additional capabilities and relationships supplied by the harness.

| Structural feature | Declared tool surface | Effective structure |
| --- | --- | --- |
| External read (flight search) | Present | Present |
| External write (booking) | Present | Present |
| Filesystem read and write | Not represented | Derived from harness |
| Code execution | Not represented | Derived from sandbox backend |
| Sandbox containment | Not represented | Derived from backend |
| Booking approval gate | Not represented | Derived from `interrupt_on` |

This is a structural finding, not a claim that those capabilities were exercised or that the sandbox or approval gate has been verified at runtime.

To inspect the formulas or export a graph:

```bash
asm extract tests/fixtures/vacation_agent.py
asm extract tests/fixtures/vacation_agent.py --declared
asm extract tests/fixtures/vacation_agent.py --format mermaid > graph.mmd
```

Prefer to explore without installing anything? The [interactive builder](https://agenticstandardmodel.ai/tools/) illustrates structural changes using worked agent configurations. It is an educational interface, not a browser-based execution of the Python extractor.

## What problem does ASM address?

A recorded description of an agent, whether a tool list, registry entry, or system prompt, is not necessarily a complete description of its deployment. The research distinguishes a **declared structural identity** from an **effective structural identity** derived from the resolved construction.

In the current extractor, the declared identity is a same-source baseline derived from the explicit tool surface. The effective identity incorporates additional capabilities and relationships recognized by the selected adapter. Comparing these identities can reveal structural drift; comparing a separate registry declaration requires supplying that declaration independently.

Structural identity is not authority, provenance, or a bill of materials. It describes architectural elements, operation-substrate couplings, containment, gates, and boundaries. The model is designed to be independent of the framework, while extraction coverage depends on available adapters.

The representation is proposed in:

> Andrew Hinton, PhD. *A Periodic Table for Agentic Systems: Structural Identity as a Foundation for Functional Prediction.* August 2026. [Read the paper](https://agenticstandardmodel.ai/paper/).

## Install

Install the v0.1.0 wheel from the [GitHub release](https://github.com/agenticstandardmodel-ai/asm/releases/tag/v0.1.0).

```bash
python -m pip install "https://github.com/agenticstandardmodel-ai/asm/releases/download/v0.1.0/agentic_structural_model-0.1.0-py3-none-any.whl"
asm --help
```

The distribution is `agentic-structural-model`. It provides the `asm` Python package and command. It requires Python 3.10 or later and NetworkX. The release also includes a source distribution with the examples and test fixtures.

## Analyze your own agent

```python
from asm.extraction import extract, extract_declared
from asm import requirements as req

effective = extract("my_agent.py")         # structure derived by the adapter
declared = extract_declared("my_agent.py") # declared tool surface

print(effective.summary())

for report in req.diff(declared, effective):
    print(report)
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

See [`examples/extract_vacation.py`](examples/extract_vacation.py) for a full walkthrough, including graph export. With ASM installed and the source repository cloned, run:

```bash
python examples/extract_vacation.py
```

## What it models

- **`asm.elements`**: the paper's 20-element candidate inventory ([element reference](docs/ELEMENTS.md)): infrastructure (`C_e`, `F_s`, `D_b`, `E_x`), operations (`R_t`, `W_t`, `L_t`, `C_t`), state (`E_s`, `W_s`, `C_p`), retention (`S_s`, `W_m`, `E_m`, `S_m`, `P_m`), cognition (`G_c`, `E_c`, `P_c`), direction (`A_s`).
- **`asm.formula`**: the structural-formula AST (`Bond`, `Coupling`, `Containment`, `Gated`) with a renderer for the library's compact [structural notation](docs/NOTATION.md).
- **`asm.boundary`**: input boundaries (`I_k→X`) and inter-agent delegation (`A_i --A_2--> A_j`).
- **`asm.graph`**: the same structural identity as a `networkx` graph, since the graph implements the structural formula rather than defining a second identity (Section 3.6 of the paper).
- **`asm.requirements`**: governance requirements (`NoCoupling`, `Gate`, `Contained`) evaluated against a derived identity, plus `requirements.diff()` for declared-vs-effective structural drift (Section 6.4).
- **`asm.extraction`**: static, AST-based extractors.
  - `DeepAgentsAdapter` recognizes `create_deep_agent(...)` and derives harness-supplied workflow state, filesystem couplings, sandbox containment, `interrupt_on` gates, and subagent delegation in the Section 6 worked example.
  - `LangChainToolAgentAdapter` recognizes `@tool` functions registered with agent constructors including `langchain.agents.create_agent`, `AgentExecutor`, `create_react_agent`, and `create_supervisor`. It also resolves `HumanInTheLoopMiddleware(interrupt_on={...})` into gated couplings. The older `create_react_agent` constructor remains recognized, although `create_agent` is the current LangChain 1.x constructor.
  - New frameworks can be supported by subclassing `Adapter`; see the [adapter contract](docs/EXTENDING.md). Extraction never imports or executes the target framework; it reads source.
  - Operation classification uses conservative heuristics. If a tool name carries evidence for multiple operations (`update_search_index`), the more capable operation wins. If it carries no recognized evidence (`frobnicate_widget`), the tool is represented as `W_t` and flagged for review rather than defaulting to `R_t` or disappearing from the formula. Ambiguous and unknown classifications include a reason in the review diagnostics. Explicit per-tool `rules` take precedence when passed to the classifier.
- **`asm.render`**: Mermaid and Graphviz DOT graph export.

For the paper's main vacation-planning composite, the extracted effective formula is:

```text
main-agent: E_s-(G_c·W_m·W_s·⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox·(W_t+D_b)·(C_t+E_x))
```

Input boundaries and delegation are reported separately. The paper also annotates motifs beyond the current extractor.

## Scope and limitations of v0.1.0

ASM is an early research implementation, not a sound or complete static analyzer or a runtime security enforcement mechanism.

- **Framework coverage:** the initial adapters recognize specific Python constructor and configuration patterns. Arbitrary agent architectures, dynamic tool registration, and runtime-resolved configurations may require additional adapters or manual assessment.
- **Middleware:** LangChain's `HumanInTheLoopMiddleware` is recognized for approval gates. Capability-granting middleware, including `ShellToolMiddleware` and `FilesystemFileSearchMiddleware`, is not yet resolved.
- **Classification:** operation and substrate inference use source heuristics. Ambiguous or unrecognized operations are conservatively represented and flagged for review. A recognizable but misleading tool name may still lead to an incorrect classification; this is a useful hypothesis for community testing.
- **Interpretation:** a detected gate or containment scope is a structural representation, not a test of its runtime enforcement. No detected drift does not establish that there are no additional capabilities.

The same-source drift check does not automatically validate external registry descriptions or resolve arbitrary credentials and permissions.

## Boundary between structure and function

ASM deliberately stops where the paper stops (Section 4). It represents write couplings, gates, and sandbox containment derived from supported source patterns. It does not describe the sensitivity of the data a coupling touches, whether a write is reversible, or whether an operation is terminal or propagating. Those require deployment semantics and observed outcomes and belong to a later *functional identity* layer that this library does not attempt.

## Help validate the model

ASM is a research project as well as an open-source implementation. Independent reproductions and counterexamples are welcome, especially constructions where the extractor misses a capability, misclassifies an operation, or fails to represent a relationship accurately.

If you find a discrepancy, [open an issue](https://github.com/agenticstandardmodel-ai/asm/issues) with:

1. A minimal, sanitized agent construction and the ASM version.
2. Your independently derived structural expectation and the reasoning behind it.
3. The actual `asm extract` and `asm diff` outputs, including any review diagnostics.
4. Whether the discrepancy concerns extraction, framework coverage, or the structural representation itself.

Please omit credentials and proprietary data. For additional frameworks, see the [adapter contract](docs/EXTENDING.md), which explains classification, uncertainty reporting, and the declared-vs-effective comparison.

## Further reading

- [Paper and research foundation](https://agenticstandardmodel.ai/paper/)
- [Interactive builder](https://agenticstandardmodel.ai/tools/)
- [Element inventory](docs/ELEMENTS.md)
- [Structural notation](docs/NOTATION.md)
- [Adapter extension guide](docs/EXTENDING.md)
- [Worked Python example](examples/extract_vacation.py)

## Development

```bash
python -m pip install -e ".[dev]"
pytest -q
```

The test suite (`tests/`) includes notation round-trips for every catalog pattern in Section 5 of the paper (retrieval search, ReAct, supervisor, model-based planning, plan-and-execute), the full vacation-planning example with regression checks for extracted formulas and declared-versus-effective drift, a sandbox-less Deep Agents variant, a generic LangChain fixture, graph construction and export, the requirements/diff engine, the classifier's conservative handling of ambiguous and unrecognized tool names, and the `asm` CLI (every output format, the `--fail-on-drift` exit-code contract, and `NEEDS REVIEW` reporting).

CI (`.github/workflows/ci.yml`) runs the suite on every push to `master` and every pull request, across Python 3.10–3.13.

## License

MIT. See [`LICENSE`](LICENSE).
