# Changelog

## Unreleased

### Report incomplete analysis

- A recognized LangChain constructor no longer needs an in-file `@tool` to be
  analyzed. Recognizing the constructor is now separate from resolving its tools.
- Tool references ASM cannot resolve (imported names, `*` unpacking, factory calls,
  undefined names, `**` keyword spreads) are kept as diagnostics with a reason and
  `file:line` instead of being skipped. Resolved tools stay in the formula.
- Approval policies that are not literal (dynamic or conditional values) are reported
  and never shown as an unconditional gate. A policy value bound to an unknown name
  was previously treated as a gate.
- `StructuralIdentity.diagnostics` and `StructuralIdentity.complete` expose coverage;
  JSON output gains a `coverage` object. Requirement results and drift reports carry
  an incomplete flag, and `diff` prints "no drift found in the analyzed portion"
  instead of "no drift" when coverage is incomplete.
- New `--fail-on-incomplete` flag on `extract` and `diff` (exit 3) and `diff --format json`.
  Existing exit codes are unchanged for complete results; with both flags, drift (exit 2)
  takes precedence.
- Plain functions passed in a tool list resolve as tools, as LangChain names them after
  the function. Tool names from `@tool("name")` are used for classification and for
  matching approval keys.

## 0.1.1 — December 9, 2026

Documentation and package metadata release. Extraction behavior and the CLI/API
are unchanged from 0.1.0.

- Replace the PyPI embedded README with conventional pip installation, complete
  minimal analysis examples, expected output, and links to developer guides.
- Add CLI/CI, Python API, declared/effective comparison, coverage and middleware
  limitations, and contributor guidance, plus runnable analysis walkthroughs.
- Improve the package summary, discovery metadata, documentation, and changelog links.
- Support explicitly authorized subsequent releases through the existing Trusted
  Publishing workflow, with a verified tag/commit, version checks, clean installs,
  regression tests, and artifact checksums before upload.

## 0.1.0 — December 9, 2026 (PyPI)

Initial PyPI publication of the existing validated 0.1.0 wheel and source archive.
