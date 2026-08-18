---
type: concept
title: Extraction Pipeline Overview (asm.extraction)
description: How extract()/extract_declared() select an Adapter, the AST helpers adapters share, the Capability intermediate representation, and how build_composite assembles a Composite from classified capabilities.
tags: [extraction, ast, adapter-pattern, structural-identity]
---

# Extraction Pipeline Overview (`asm.extraction`)

`asm.extraction` is the static, AST-based subsystem that turns Python agent
source into a [`StructuralIdentity`](../core-model/boundary-and-identity.md).
It never imports or executes the target agent framework — extraction reads
source text only, so it works even when the framework isn't installed in
the extractor's environment (`asm/extraction/ast_utils.py` docstring,
Section 3.2/6.1 of the paper: two observers applying the same rules to the
same resolved construction should get the same answer).

## Entry points

```python
from asm.extraction import extract, extract_declared

effective = extract("my_agent.py")       # resolved deployment closure
declared  = extract_declared("my_agent.py")  # tool lists only
```

Both are thin wrappers in `asm/extraction/resolver.py` around
`extract_from_source(path_or_code, declared_only, adapters=None)`:

1. `_read_source` accepts either a file path or raw source text (a string
   containing no newline that either ends in `.py` or exists on disk is
   treated as a path).
2. `ast_utils.parse(source)` builds the AST; `ast_utils.build_symtable(tree)`
   builds a flat symbol table (see below).
3. Each registered `Adapter` in `ADAPTERS` (or the caller's own `adapters=`
   list) is tried in order via `adapter.applies(tree, symtab)`; the first
   one that returns `True` runs `adapter.extract(tree, symtab, source_name,
   declared_only)` and its result is returned.
4. If no adapter applies, `extract_from_source` raises `ValueError` naming
   every adapter it tried.

```python
ADAPTERS: list[Adapter] = [
    DeepAgentsAdapter(),          # tried first — most framework-specific
    LangChainToolAgentAdapter(),  # generic fallback
]
```

Order matters: `DeepAgentsAdapter.applies()` matches only
`create_deep_agent(...)` calls, so a generic LangChain construction falls
through to `LangChainToolAgentAdapter`. See [Adding a New Framework
Adapter](extending-adapters.md) for how new frameworks register into (or
bypass) this list.

```mermaid
sequenceDiagram
    participant Caller
    participant Resolver as resolver.extract_from_source
    participant AST as ast_utils
    participant Adapter as ADAPTERS[i]
    participant Common as adapters.common.build_composite

    Caller->>Resolver: extract(path_or_code)
    Resolver->>AST: parse(source); build_symtable(tree)
    loop each adapter in ADAPTERS
        Resolver->>Adapter: applies(tree, symtab)?
        alt matches
            Resolver->>Adapter: extract(tree, symtab, source_name, declared_only)
            Adapter->>Common: build_composite(...) per composite
            Common-->>Adapter: Composite
            Adapter-->>Resolver: StructuralIdentity
        end
    end
    Resolver-->>Caller: StructuralIdentity (kind="effective"|"declared")
```

## The `Adapter` interface

```python
class Adapter:
    name: str = "base"
    def applies(self, tree: ast.Module, symtab: SymbolTable) -> bool: ...
    def extract(self, tree, symtab, source_name=None, declared_only=False) -> StructuralIdentity: ...
```

`applies()` should be a cheap static check (e.g. "does this source call a
known factory function?"). `extract()` must honor the `declared_only`
contract: when `True`, derive identity using *only* what a developer
explicitly wrote — no harness defaults, no implicitly-granted gates or
containment (this is what makes [`requirements.diff()`](../governance/requirements-and-drift.md)
meaningful). See [Adding a New Framework Adapter](extending-adapters.md) for
the full extension recipe, and [DeepAgents](deepagents-adapter.md) /
[LangChain generic](langchain-adapter.md) for the two adapters shipped
today.

## Shared AST helpers (`asm.extraction.ast_utils`)

Dependency-free helpers used by every adapter:

* `parse(source)` / `build_symtable(tree)` — the symbol table maps every
  top-level `name = <expr>` assignment to its RHS node (last assignment
  wins) and every top-level `def`/`class` to its own node. Only
  single-target, plain-name assignments are tracked.
* `literal_value(node, symtab, _depth=0)` — best-effort resolution of an AST
  node to a plain Python value: constants resolve directly; list/tuple
  elements that are bare `Name`s resolve to their identifier *string*
  (rather than recursing) so callers can look them up in `symtab`
  themselves; dict key/value pairs resolve similarly; a bare `Name` at the
  top level recurses into `symtab` exactly once, falling back to the
  identifier string. Depth-capped at 25 as a cycle safety valve.
* `resolve(name_or_node, symtab)` — resolves a string identifier through
  `symtab` to its defining node, or passes an AST node through unchanged.
* `call_name(call)` — the bare function/attribute name a `Call` targets
  (`create_deep_agent` for both `create_deep_agent(...)` and
  `deepagents.create_deep_agent(...)`).
* `call_kwargs(call)` — `{kw.arg: kw.value}` for a call's keyword arguments.
* `find_calls(tree, name)` — every `Call` node in the tree targeting `name`.
* `attribute_call_bases(node)` — every base identifier of an attribute-style
  call within `node` (e.g. `flight_api` for `flight_api.search(...)`) — used
  as a substrate-classification hint (see [Classification](classification.md)).
* `find_tool_functions(tree)` — every function decorated with `@tool`
  (bare, called, plain, or `module.tool`), returning
  `dict[name, ToolFunctionInfo]` where `ToolFunctionInfo` carries the
  function's docstring and `attribute_call_bases()` computed over its body
  as `substrate_hints`.

## The `Capability` intermediate representation

```python
@dataclass
class Capability:
    tool_name: str
    agent: str
    operation: Optional[str]     # element symbol, e.g. "R_t"; None for pure-state rows
    substrate: Optional[str] = None
    gated: bool = False
    contained: Optional[str] = None
    origin: str = "declared"     # "declared" | "harness"
    confidence: str = "high"     # "high" | "low" | "none"
    reason: str = ""
```

`Capability` is the row-per-reachable-capability intermediate representation
every adapter builds before assembling a `Composite` — one row mirrors
Table 4 of the paper (the capability-to-element derivation table). Both
shipped adapters build these by calling [`classify_operation` /
`resolve_operation` / `classify_substrate`](classification.md) and carrying
`confidence`/`reason` through unchanged. `needs_review` is `True` when
`operation is not None and confidence != "high"`.

## Assembling a `Composite`: `adapters.common.build_composite`

```python
def build_composite(
    name, *, include_gc=True, include_wm=True, workflow_state=False,
    sandbox_couplings=None, loose_harness_couplings=None,
    capabilities=None, response_channel=False, input_boundary=False,
    metadata=None,
) -> Composite: ...
```

`build_composite` assembles the formula's children in a fixed order, the
same order the paper's worked examples use: **cognition/retention/state
core** (`G_c`, `W_m`, `W_s` when applicable) → **containment scope** (a
`Containment` wrapping `sandbox_couplings`, if any) → **loose harness
couplings** not wrapped in a scope → **declared operation couplings** (one
`Coupling`, optionally `Gated`, per `Capability` with `operation is not
None`) → **outward response channel** (`Coupling("C_t", "E_x")`) last.

Two invariants enforced here, both defending against *understating*
capability (see [Classification](classification.md) for the fuller
argument):

* A `Capability` with `operation is None` is **skipped** — legitimate only
  for pure-state/relationship rows (workflow state, delegation) that
  adapters assemble directly rather than through a `Capability`. An
  unclassified *tool* must never reach `build_composite` with
  `operation=None`; callers must route it through
  `classify.resolve_operation()` first, which applies the fail-safe
  operation instead of leaving it `None`
  (`tests/test_classifier_failsafe.py::test_pure_state_rows_are_still_skipped`
  vs. `test_unclassified_tool_still_appears_in_the_formula`).
* Every non-`"high"`-confidence row is collected into
  `composite.metadata["review"]` — what [`asm extract`/`asm
  diff`](../cli.md) print as `NEEDS REVIEW`.

## Focused tests

* `tests/test_generic_langchain_extraction.py` and
  `tests/test_deepagents_no_sandbox.py` exercise the full
  `extract()` → adapter → `build_composite` pipeline end to end against
  realistic fixtures.
* `tests/test_classifier_failsafe.py::test_unclassified_tool_still_appears_in_the_formula`
  and `test_pure_state_rows_are_still_skipped` unit-test `build_composite`'s
  two invariants directly.

## The maintained end-to-end walkthrough

[`examples/extract_vacation.py`](/examples/extract_vacation.py) is the
repository's runnable demonstration of the whole pipeline together: it calls
`extract()` and `extract_declared()` on the vacation-planning fixture,
prints both `.summary()`s, runs `requirements.diff()` between them, and
prints a Mermaid graph via `StructuralGraph.from_identity(effective)`. `pip
install -e .` then `python examples/extract_vacation.py` reproduces the
README's `asm diff` walkthrough output.

## Validation

```bash
pytest -q tests/test_generic_langchain_extraction.py tests/test_deepagents_no_sandbox.py
python examples/extract_vacation.py   # full walkthrough, human-readable output
```

## Related pages

* [Classification](classification.md) — how `Capability.operation`/`substrate` get filled in.
* [DeepAgents Adapter](deepagents-adapter.md) / [LangChain Generic Adapter](langchain-adapter.md) — the two shipped adapters.
* [Adding a New Framework Adapter](extending-adapters.md) — the extension recipe.
* [Boundary and Identity](../core-model/boundary-and-identity.md) — the `Composite`/`StructuralIdentity` types `build_composite` produces.
