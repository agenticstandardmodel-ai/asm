# Getting started with ASM

ASM analyzes Python source without importing or executing it. These commands work without model credentials or the target framework.

## Try the 0.3.0rc5 release candidate

In a clean Python 3.10+ virtual environment, install the candidate explicitly and replace `path/to/agent.py` with the file containing your agent.

```bash
python -m pip install "agentic-structural-model==0.3.0rc5"
asm agents path/to/agent.py
```

This command can derive partial formulas inside factories with required arguments.
It does not require an application configuration. See [Agent definitions and
formulas](AGENT_DEFINITIONS.md) for a bundled example, selection and JSON/drawing
output. The candidate command is not part of the published 0.2.0 package.

## Install in a clean environment

The unpinned commands below install the stable release. Use a separate environment to compare it with the candidate.

Select a Python interpreter version 3.10 or later. On macOS/Linux:

```bash
python3 --version
python3 -m venv .venv
source .venv/bin/activate
python -m pip install agentic-structural-model
```

If `python3` reports an older version, select an installed newer interpreter (for example `python3.13`) for the `venv` command. On Windows PowerShell with Python 3.13 installed:

```powershell
py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install agentic-structural-model
```

Verify the distribution and command:

```bash
python -c "import asm; from importlib.metadata import version; print(asm.__version__, version('agentic-structural-model'))"
asm --help
```

For release 0.2.0 the version command prints `0.2.0 0.2.0`. Pin with `python -m pip install "agentic-structural-model==0.2.0"` when reproducing a result. If `asm` is not on PATH, activate the environment or use `python -m asm.cli --help`. If pip reports no matching distribution, first check the interpreter version and selected package index. The install name is not `asm`.

## Analyze a minimal LangChain construction

Save this as `my_agent.py`:

```python
from langchain.agents import create_agent
from langchain_core.tools import tool


@tool
def search_docs(query: str) -> str:
    """Search the help center."""
    return help_center_api.search(query)


agent = create_agent(model="example-model", tools=[search_docs])
```

This is an **analysis fixture**, not a runnable agent. Its model and service client are deliberately unspecified. Run ASM, not `python my_agent.py`:

```bash
asm extract my_agent.py
asm extract my_agent.py --declared
asm diff my_agent.py
```

Both views have the formula `E_s-(G_c·W_m·(R_t+E_x)·(C_t+E_x))`, so the comparison prints `agent: no drift`.

| Term | Meaning in this example |
| --- | --- |
| `E_s` | Execution state containing the other elements |
| `G_c` | Generative cognition |
| `W_m` | Working memory |
| `R_t+E_x` | Read coupled to an external interface |
| `C_t+E_x` | Outward communication supplied by the generic adapter in both views |
| `I_ext→E_s` | External input boundary, reported separately from the formula |

See [notation](NOTATION.md) for bonds, couplings, gates, and containment.

## Observe a gate-only difference

In `my_agent.py`, add this import:

```python
from langchain.agents.middleware import HumanInTheLoopMiddleware
```

Replace the final assignment with:

```python
agent = create_agent(
    model="example-model",
    tools=[search_docs],
    middleware=[HumanInTheLoopMiddleware(interrupt_on={"search_docs": True})],
)
```

Run `asm diff my_agent.py` again. The effective formula is now:

```text
E_s-(G_c·W_m·(R_t+E_x)[gated]·(C_t+E_x))
```

ASM reports drift because a gate changed the formula, even though the element set is unchanged. This is a demonstration of source recognition only. To run a real approval workflow, supply the framework's required checkpointing, model, and service setup separately.

## Reproduce the Deep Agents worked example

Download [vacation_agent.py from v0.1.0](https://raw.githubusercontent.com/agenticstandardmodel-ai/asm/v0.1.0/tests/fixtures/vacation_agent.py), or use curl:

```bash
curl -fL https://raw.githubusercontent.com/agenticstandardmodel-ai/asm/v0.1.0/tests/fixtures/vacation_agent.py -o vacation_agent.py
asm diff vacation_agent.py
asm extract vacation_agent.py --format json > identity.json
asm extract vacation_agent.py --format mermaid > graph.mmd
asm extract vacation_agent.py --format dot > graph.dot
```

There are three composites: `main-agent`, `flights-agent`, and `hotel-agent`. Both travel subagents gain `C_e`, `F_s`, and `L_t` in the element comparison. Their effective formulas additionally represent filesystem access, sandboxed execution, and gated booking. The main agent gains workflow state, harness couplings, and a response channel. Delegation appears in extraction output and graphs; `diff()` does not compare the delegation edges.

The fixture contains undeclared application clients and sandbox setup calls, but ASM never executes them. Installing Deep Agents, creating a sandbox, or setting an API key is unnecessary for this analysis.

## Run the Python walkthroughs

The wheel installs the library and command, not the repository's `examples/` or `tests/` directories. For the walkthrough scripts, clone a source checkout:

```bash
git clone https://github.com/agenticstandardmodel-ai/asm.git
cd asm
python examples/inspect_agent.py
python examples/inspect_agent.py tests/fixtures/vacation_agent.py
python examples/extract_vacation.py
```

`inspect_agent.py` defaults to its adjacent minimal fixture and prints extraction, drift, review diagnostics, a no-write requirement result, and Mermaid. An explicit source path is relative to your working directory. `extract_vacation.py` resolves the paper fixture relative to the script.

Use the [Python API guide](PYTHON_API.md) to analyze your own saved source, author an independent baseline, or enforce a requirement. Review [coverage and limitations](LIMITATIONS.md) before interpreting a match as evidence about a deployment.
