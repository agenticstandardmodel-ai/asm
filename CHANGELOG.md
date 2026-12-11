# Changelog

## 0.2.0 (December 11, 2026)

Multi-file LangChain support with explicit coverage reporting. Formulas for
complete single-file inputs are unchanged from 0.1.1; JSON output gains a
`coverage` object and per-composite `metadata.tools`.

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

### Resolve bounded local imports

- Tool references bound by local imports are followed into other files under the
  project source root: absolute and relative `from ... import`, aliases, `import pkg`
  with `pkg.tool`, and re-exports through `__init__.py`. Resolution reads and parses
  source only. It never imports or executes target code, installs dependencies, or
  calls `importlib`/`find_spec`.
- The project root defaults to the entry file's directory, or the directory above its
  outermost enclosing regular package; `--root` (CLI) and `root=` (API) set it
  explicitly. Missing modules, import cycles, ambiguous module locations, references
  outside the root (including through symlinks), and the depth and file limits are
  reported as unresolved. Raw source text without a path stays in single-file mode.
- The Python binding, the definition, and the public tool name are kept apart, so an
  alias or a file move leaves the formula and approval gates unchanged. Each
  composite's `metadata.tools` records every resolved tool's public name, binding,
  function, definition location, and reference location.
- Imported `interrupt_on` mappings resolve the same way as tools.

### Resolve literal lists

- Imported lists and tuples are followed, and literal `*LIST` unpacking and
  `LIST_A + LIST_B` concatenation expand in source order. Dynamic expressions,
  factories and registries stay unresolved with explicit diagnostics.
- Middleware other than `HumanInTheLoopMiddleware` (on `create_agent` and
  `create_deep_agent`) and a supervisor's agents are reported as unmodeled in the
  effective view, so the declared inventory can be complete while runtime coverage is not.
- Each resolved tool records its call site in the constructor's list alongside its
  reference and definition.
- Add a self-contained regression fixture shaped like the CopilotKit LangGraph Python
  starter, and check multi-file extraction from the installed wheel in CI.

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
