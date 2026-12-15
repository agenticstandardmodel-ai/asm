# CLI reference

The **0.3.0rc5 candidate** provides the agent-first command:

```bash
asm agents path/to/agent.py --root path/to/source
asm agents path/to/agent.py --root path/to/source --format json
asm agents path/to/agent.py --root path/to/source --select build_agent --format mermaid
asm agents path/to/agent.py --root path/to/source --select build_agent --bindings parameters.json --format json
```

It derives formulas for recognized agent definitions, including parameterized
factories, and keeps source alternatives separate. It does not require an
application configuration or host evidence. See [Agent definitions and formulas](AGENT_DEFINITIONS.md)
for selection, coverage, exit codes and the distinction between definitions and
runtime instances.

For the new 0.3 release-candidate `asm snapshot` and `asm compare` commands, see
[Application snapshots and revision comparison](APPLICATION_SNAPSHOTS.md).

Snapshot output supports JSON and text application reports, plus Mermaid and DOT
drawings of the partial ASM identity:

```bash
asm snapshot --root . --config asm.toml --format mermaid > identity.mmd
```

This drawing uses the original element and boundary notation. Application graph
nodes are not new theoretical elements. Unknown source coverage is printed to
stderr; `--fail-on-incomplete` returns exit 3 when any coverage remains unknown.
The `extract` and `diff` commands documented below keep their existing behavior.

The `asm` command is installed by `python -m pip install agentic-structural-model`. These commands describe v0.2.0. `--root`, `--fail-on-incomplete`, and `diff --format json` were added in 0.2.0 and are not in v0.1.1. `python -m asm.cli` is an alternative using the active Python interpreter.

```text
asm [-h] {extract,diff} ...
asm extract [-h] [--declared] [--format {text,json,mermaid,dot}] [--root ROOT] [--fail-on-incomplete] source
asm diff [-h] [--fail-on-drift] [--fail-on-incomplete] [--format {text,json}] [--root ROOT] source
```

`source` should name an existing Python file, such as `my_agent.py` from [Getting started](GETTING_STARTED.md). Paths are relative to the current working directory; quote paths containing spaces. The CLI does not scan directories, consume stdin, or compare two files.

## Extract

```bash
asm extract my_agent.py
asm extract my_agent.py --declared
asm extract my_agent.py --format json > identity.json
asm extract my_agent.py --format mermaid > graph.mmd
asm extract my_agent.py --format dot > graph.dot
```

| Option | Behavior |
| --- | --- |
| No options | Effective identity as text: composites, formulas, input boundaries, delegation |
| `--declared` | Same-source explicit-tool baseline, omitting supported harness additions |
| `--format text` | Human-readable summary; operation review diagnostics go to stderr |
| `--format json` | Identity dictionary, including `kind`, `source`, `composites`, and `delegations`; review rows are under each composite's `metadata.review` when present |
| `--format mermaid` | Mermaid graph text, with no separate review diagnostics |
| `--format dot` | Graphviz DOT text, with no separate review diagnostics |

Graph export does not require Graphviz. Turning DOT into an image does require the separately installed Graphviz `dot` executable, for example `dot -Tsvg graph.dot -o graph.svg`. Mermaid text can be opened in a Mermaid-compatible viewer. Neither graph format includes the full classification review metadata; retain JSON or text output alongside it.

## Compare declared and effective structure

```bash
asm diff my_agent.py
asm diff my_agent.py --fail-on-drift
```

Reports are sorted by composite name. Each changed composite prints added/removed element symbols and both formulas. Changes in gate, containment, coupling, or formula order can report drift without changing the element set. The comparison uses rendered strings, not semantic graph equivalence.

This command derives both views from the same source file. It does not retrieve an external registry, compare saved JSON documents, or report changes to delegation edges, input boundaries, or metadata. For a separately authored baseline, use the [Python API](PYTHON_API.md#compare-an-independent-declaration).

`diff --format json` includes drift and coverage in structured output. Text mode prints effective-identity operation review diagnostics to stderr. A review diagnostic alone does not make the command fail.

## Exit codes and errors

| Invocation/result | Exit code |
| --- | --- |
| Successful extraction | `0` |
| `diff` without `--fail-on-drift`, with or without drift | `0` |
| `diff --fail-on-drift`, no drift | `0` |
| `diff --fail-on-drift`, drift found | `2` |
| `--fail-on-incomplete`, analysis incomplete and no failing drift | `3` |
| `diff --fail-on-drift --fail-on-incomplete`, drift found and analysis incomplete | `2` (both facts are in `--format json` output) |
| No adapter recognizes the construction (`ValueError`) | `1`, with `error: ...` on stderr |
| Invalid command or option (argument parsing) | `2`, with usage/error text |

Exit 2 is not an unambiguous drift signal: argument errors use the same code. Check the command's report and stderr. Invalid Python, unreadable files, and some malformed or missing paths can produce an uncaught exception and a nonzero exit; the CLI does not normalize every failure into a structured diagnostic. In particular, the underlying resolver treats a nonexistent path as source text. Confirm the file exists before calling it in automation.

## Local imports and the project root

When `source` is a file, tool references bound by local imports are followed into other files under the project source root. ASM reads and parses those files and never imports or runs them. By default the root is the source file's directory, or, when that directory is a regular package (it has `__init__.py`), the directory above the outermost enclosing package. Pass `--root DIR` to set it explicitly, for example `--root src` for a `src/` layout. Modules outside the root, missing modules, cycles, and ambiguous module locations are reported as incomplete analysis.

## Incomplete analysis

When an adapter recognizes a constructor but cannot resolve part of its configuration, such as a tool reference it cannot trace to a definition, a `**` keyword spread, or a non-literal approval policy, it keeps the tools it did resolve and records each gap with a reason and `file:line`. Text output prints these under `INCOMPLETE ANALYSIS` on stderr. JSON output from `extract` carries them under `coverage`, and `diff --format json` carries them per report alongside `drifted` and `complete`.

An incomplete result never prints a bare `no drift`. It prints `no drift found in the analyzed portion` with the number of gaps, because a tool ASM could not see cannot show up as drift. Use `--fail-on-incomplete` in CI to fail on these results (exit 3).

A `NEEDS REVIEW` message means an operation classification was ambiguous or unknown. It is separate from drift. JSON users should check `metadata.review`; no warning is not proof of comprehensive extraction. See [limitations](LIMITATIONS.md).

## Use in CI

After checking out a repository containing a supported `my_agent.py`, this GitHub Actions job fails on drift or command errors:

```yaml
name: Check agent structure
on: [push, pull_request]
jobs:
  structure:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@34e114876b0b11c390a56381ad16ebd13914f8d5 # v4.3.1
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065 # v5.6.0
        with:
          python-version: '3.13'
      - run: python -m pip install "agentic-structural-model==0.2.0"
      - run: test -f my_agent.py && asm diff my_agent.py --fail-on-drift
```

Choose this check only if any same-source formula difference should fail your pipeline. Deep Agents intentionally produces drift from harness additions; a gate addition can also produce drift. Do not suppress failures blindly to accommodate those cases. For an intended architecture, compare an independent baseline or evaluate explicit requirements, as in the [Python API guide](PYTHON_API.md). That guide also shows how to fail on review diagnostics. None of these checks prove runtime enforcement or cover unresolved middleware.

The ASM repository's own CI tests Python 3.10–3.13, builds the wheel and source archive, checks metadata with Twine, and runs the suite against the installed wheel. It is separate from the manually invoked, initial-version publishing workflow described in [release maintenance](PYPI_RELEASE.md).
