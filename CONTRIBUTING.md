# Contributing to asm

Thanks for considering a contribution. `asm` implements a specific,
falsifiable representation from a named paper (see the README) — that
makes most contributions fall into one of a few clear shapes, described
below.

## Development setup

```bash
git clone https://github.com/agenticstandardmodel-ai/asm.git
cd asm
python3 --version         # choose an installed Python >=3.10
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m pytest -q
```

On Windows, use `py -3.13 -m venv .venv` (or another installed Python >=3.10)
and `.venv\Scripts\Activate.ps1` in PowerShell. The core tests do not need
LangChain, Deep Agents, model keys, or Graphviz.

CI (`.github/workflows/ci.yml`) runs the same suite on every push to
`master` and every pull request, across Python 3.10–3.13. Run
`python -m pytest -q` before opening a PR. CI also builds the wheel
and source archive, checks their metadata, and runs tests against the installed
wheel. Local success on one Python version does not replace the CI matrix.

## Where contributions are most valuable

The core model (`asm/elements.py`, `asm/formula.py`, `asm/boundary.py`,
`asm/graph.py`, `asm/identity.py`, `asm/requirements.py`) is stable and
framework-agnostic; it implements the paper's fixed vocabulary and
shouldn't need to change often. The open surface area is almost entirely
in `asm/extraction/`:

1. **New framework adapters.** We have `DeepAgentsAdapter` and a generic
   `@tool`-based LangChain fallback. LangGraph `StateGraph`, CrewAI,
   AutoGen, the OpenAI Agents SDK, and any in-house harness are all
   unclaimed. See [`docs/EXTENDING.md`](docs/EXTENDING.md) for the
   `Adapter` interface — each one is a self-contained subclass with an
   `applies()` check and an `extract()` that knows that framework's
   harness-supplied capabilities.
2. **Classification heuristics.** `asm/extraction/classify.py` guesses a
   tool's operation and substrate from its name/docstring. It's
   deliberately heuristic and overridable, and it fails safe on purpose
   (see below) — but the keyword lists will always be incomplete against
   the full space of real tool names. PRs adding verbs it misses, with a
   regression test, are welcome.
3. **Runtime/dynamic resolution.** Everything today is static (AST-based)
   analysis. Deployments that bind tools, permissions, or backends
   dynamically need runtime resolution or instrumentation instead of (or
   in addition to) source inspection — this is unbuilt.

## The one invariant that isn't negotiable

`asm` exists to catch capability a declaration *understates* — so every
classification ambiguity must resolve toward the *more* capable
operation, and an unrecognized tool must never silently disappear from a
derived formula or silently become a read. This is enforced by
`classify.resolve_operation()` and documented in `docs/EXTENDING.md`'s
"Classifying operations: the fail-safe contract." A new adapter that
routes around it (e.g. reintroducing an `operation or "R_t"` default) will
be asked to fix that before anything else.

## Tests

- `tests/fixtures/vacation_agent.py` is the paper's own Deep Agents
  worked example from Section 6. The regression tests in
  `tests/test_vacation_extraction.py` check the library’s compact formulas
  and declared-versus-effective drift. This must keep passing
  byte-for-byte; if a change legitimately alters that output, say so
  explicitly in the PR and explain why.
- New adapters should ship a fixture under `tests/fixtures/` plus a test
  file, following the existing `test_*_extraction.py` pattern.
- Classifier changes should include the ambiguous/unclassified case they
  fix, not just the case they add — see
  `tests/test_classifier_failsafe.py` for the shape.

## Reporting bugs / proposing changes

Open a GitHub issue or PR. For anything beyond a small fix, opening an
issue first to agree on the approach saves rework — especially for new
adapters, since the `Adapter` interface itself may need to grow to fit a
framework we haven't seen yet.

## Documentation and examples

Start with [Getting started](docs/GETTING_STARTED.md), the [CLI reference](docs/CLI.md),
and the [Python API guide](docs/PYTHON_API.md). Keep supported patterns and
[limitations](docs/LIMITATIONS.md) aligned with the source and fixtures.
When changing an example, run the exact documented commands in a clean environment.
Distinguish source-only agent fixtures from scripts users should execute; extraction
must not need target-framework imports or model credentials.

From a checkout with ASM installed:

```bash
python examples/inspect_agent.py
python examples/inspect_agent.py tests/fixtures/vacation_agent.py
python examples/extract_vacation.py
```

Use the published `agentic-structural-model==0.2.0` in a separate environment to
check guidance aimed at released-package users. If new behavior only exists on
`master`, label it accordingly instead of promising it in a PyPI quickstart.

## Counterexamples and PRs

Include the ASM version, Python version, relevant target-framework version,
a minimal sanitized construction, expected structure with your reasoning, and
actual extraction/diff output with review diagnostics. Explain whether the issue
concerns extraction coverage, classification, a relationship, or the model itself.
For middleware work, test capabilities it grants as well as gates it imposes.

Keep PRs focused. Describe the trigger, changed behavior, and validation. Add a
fixture/regression test for extraction or classification changes; show executed
examples for documentation changes. Avoid credentials and proprietary source.
Do not hand-edit generated `openwiki/` pages; update source documentation instead.

Package publication is separate from documentation work. A README merge changes
GitHub, while PyPI's embedded README needs an explicitly authorized new version.
See [documentation and release maintenance](docs/PYPI_RELEASE.md). Do not bump a
version or dispatch publication as part of an ordinary documentation PR.

## Code of Conduct

This project follows the [Code of Conduct](CODE_OF_CONDUCT.md).
