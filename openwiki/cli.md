---
type: concept
title: asm Command-Line Interface (asm.cli)
description: The asm extract and asm diff subcommands, their output formats, the NEEDS REVIEW reporting path for low-confidence classifications, and the --fail-on-drift exit-code contract.
tags: [cli, entrypoint, extraction, drift]
---

# `asm` Command-Line Interface (`asm.cli`)

`asm.cli` is the console-script entry point registered in
`pyproject.toml` (`[project.scripts] asm = "asm.cli:main"`). It is a thin
`argparse`-based wrapper over [`asm.extraction`](extraction/overview.md),
[`asm.graph`](core-model/graph.md), and
[`asm.requirements`](governance/requirements-and-drift.md) — it contains no
extraction or rendering logic of its own.

## `asm extract <source> [--declared] [--format {text,json,mermaid,dot}]`

```python
def _cmd_extract(args: argparse.Namespace) -> int:
    fn = extract_declared if args.declared else extract
    identity = fn(args.source)
    ...
```

* Calls [`extract()` or `extract_declared()`](extraction/overview.md#entry-points)
  depending on `--declared`.
* `--format text` (default) prints `identity.summary()` (see
<!-- openwiki: broken internal link [core-model/boundary-and-identity.md#summary-__str__] heading anchor "summary-__str__" does not exist in "core-model/boundary-and-identity.md". Fix the href or restore the target, then delete this comment. -->
  [`StructuralIdentity.summary()`](core-model/boundary-and-identity.md#summary-__str__)),
  then `_print_review(identity)`.
* `--format json` prints `json.dumps(identity.to_dict(), indent=2)`.
* `--format mermaid`/`--format dot` build a
  `StructuralGraph.from_identity(identity)` and print
  [`sg.to_mermaid()` / `sg.to_dot()`](render/graph-export.md).
* A `ValueError` from extraction (no adapter recognized the source) prints
  `"error: <message>"` to stderr and returns exit code `1`.

## `asm diff <source> [--fail-on-drift]`

```python
def _cmd_diff(args: argparse.Namespace) -> int:
    declared = extract_declared(args.source)
    effective = extract(args.source)
    reports = req.diff(declared, effective)
    ...
```

Runs [`requirements.diff()`](governance/requirements-and-drift.md#declared-vs-effective-diff-diff-and-driftreport)
against the same source's declared and effective identities, prints every
`DriftReport` (`str(r)` — the `DRIFT DETECTED`/`no drift` multi-line format),
then `_print_review(effective)`. Returns exit code `2` **only if** any
report `drifted` **and** `--fail-on-drift` was passed — otherwise `0` even
when drift is detected, making `--fail-on-drift` the opt-in flag for using
`asm diff` as a CI gate.

## `NEEDS REVIEW`: `_print_review`

```python
def _print_review(identity) -> bool:
    rows = [(c.name, r) for c in identity.composites.values() for r in c.metadata.get("review", [])]
    if not rows:
        return False
    print("\nNEEDS REVIEW — operation elements inferred under ambiguity:", file=sys.stderr)
    ...
```

Collects every `review` entry [`build_composite`](extraction/overview.md#assembling-a-composite-adapterscommonbuild_composite)
stashed in `composite.metadata["review"]` for low-confidence
[classifications](extraction/classification.md), and prints them to
**stderr** (not stdout) so they don't pollute `--format json`/`mermaid`/`dot`
output but are still visible to a human or CI log. Both `_cmd_extract` and
`_cmd_diff` call this unconditionally — a structural identity is only as
trustworthy as its weakest classification, so the CLI never reports one
without also reporting what it had to guess at.

<!-- openwiki: mermaid parse failed and this diagram was converted to a text fence so it does not break rendering. Fix the diagram source and restore the mermaid fence. Parser error: Heuristic: an unescaped angle bracket inside a label breaks rendering; rephrase the label. -->
```text
flowchart TB
    Start["asm extract / asm diff"] --> Parse["argparse: build_parser()"]
    Parse --> Extract["extract() / extract_declared()"]
    Extract -->|ValueError| Err["print error, exit 1"]
    Extract --> Format{--format}
    Format -->|text| Summary["identity.summary()"]
    Format -->|json| JSON["json.dumps(identity.to_dict())"]
    Format -->|mermaid/dot| Graph["StructuralGraph.from_identity -> to_mermaid()/to_dot()"]
    Summary --> Review["_print_review(identity) -> stderr"]
    JSON --> Done["exit 0"]
    Graph --> Done
    Review --> Done
```

## Usage reference

```bash
asm extract my_agent.py                    # text summary (effective)
asm extract my_agent.py --declared         # declared-only
asm extract my_agent.py --format json
asm extract my_agent.py --format mermaid > graph.mmd
asm extract my_agent.py --format dot > graph.dot
asm diff my_agent.py                       # declared-vs-effective drift report
asm diff my_agent.py --fail-on-drift        # exit 2 if any composite drifted
```

## Focused tests

The CLI itself has no dedicated unit test file — its behavior is a thin
pass-through over `extract`/`extract_declared`/`requirements.diff`/
`StructuralGraph`, each covered directly by the test suites linked above
([extraction pipeline](extraction/overview.md#focused-tests),
[requirements/drift](governance/requirements-and-drift.md#focused-tests),
[graph export](render/graph-export.md#focused-tests)). Validate CLI wiring
manually against a real fixture:

```bash
asm extract tests/fixtures/vacation_agent.py
asm diff tests/fixtures/vacation_agent.py
```

## Related pages

* [Extraction Pipeline Overview](extraction/overview.md) — `extract`/`extract_declared`.
* [Requirements and Drift](governance/requirements-and-drift.md) — `requirements.diff()` / `DriftReport`.
* [Graph Export](render/graph-export.md) — `--format mermaid`/`--format dot`.
