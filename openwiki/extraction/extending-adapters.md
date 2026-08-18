---
type: how-to
title: Adding a New Framework Adapter
description: The complete evidence-backed extension surface for teaching asm a new agent framework - subclassing Adapter, honoring the fail-safe classification and declared-vs-effective contracts, and registering or passing the adapter.
tags: [extraction, adapter, extensibility, framework-independence]
---

# Adding a New Framework Adapter

`asm` is framework-independent by design (Section 3.2, "substrate
independence" — the twenty-[element](../core-model/elements.md) inventory
and [notation](../core-model/formula.md) are meant to describe *any* agent
construction). New frameworks (a raw LangGraph `StateGraph`, CrewAI,
AutoGen, OpenAI's Agents SDK, a hand-rolled harness, ...) get support purely
by adding an [`Adapter`](overview.md#the-adapter-interface) — no changes to
the core model are needed. This page is the complete extension recipe;
`docs/EXTENDING.md` is the canonical source it's derived from.

## 1. Subclass `Adapter`

```python
from asm.extraction.adapters.base import Adapter
from asm.identity import StructuralIdentity

class MyFrameworkAdapter(Adapter):
    name = "my-framework"

    def applies(self, tree, symtab) -> bool:
        ...  # cheap static check, e.g. a call to a known factory function

    def extract(self, tree, symtab, source_name=None, declared_only=False) -> StructuralIdentity:
        # 1. find the declared tool/capability list(s) via asm.extraction.ast_utils
        # 2. classify each with asm.extraction.classify.classify_operation /
        #    classify_substrate, then pass through classify.resolve_operation
        # 3. add any capabilities YOUR harness implicitly supplies, when
        #    declared_only is False (see DeepAgentsAdapter for the pattern)
        # 4. assemble Composite objects with asm.extraction.adapters.common.build_composite
        ...
```

See [`DeepAgentsAdapter`](deepagents-adapter.md) for a complete worked
example of a harness-aware adapter (implicit capabilities, sandbox
detection, gating, delegation) and
[`LangChainToolAgentAdapter`](langchain-adapter.md) for the minimal case
(declared == effective, no harness-specific inference).

## 2. Honor the fail-safe classification contract

`classify_operation()` returns `operation=None` when it recognizes nothing.
**Adapters must not substitute a default themselves** — route the result
through `classify.resolve_operation()`:

```python
from asm.extraction.classify import (
    classify_operation, classify_substrate, resolve_operation,
)

op = resolve_operation(classify_operation(tool_name, docstring))
substrate, why = classify_substrate(*substrate_hints)

Capability(
    tool_name=tool_name, agent=label,
    operation=op.operation, substrate=substrate,
    confidence=op.confidence, reason=op.reason,   # carry these through
)
```

Full rationale (fail-safe direction, the two invariants an adapter must
never violate, how `confidence`/`reason` feed the `NEEDS REVIEW` CLI
output) is documented on [Classification](classification.md) — read it
before writing a new adapter's classification calls.

## 3. Register it

```python
from asm.extraction.resolver import ADAPTERS
from my_package.adapter import MyFrameworkAdapter

ADAPTERS.insert(0, MyFrameworkAdapter())  # order matters: specific adapters first
```

or pass it explicitly per call, without mutating the shared registry:

```python
from asm.extraction import extract_from_source
extract_from_source("agent.py", adapters=[MyFrameworkAdapter()])
```

`ADAPTERS` order determines which adapter's `applies()` gets to answer
first (see [Extraction Pipeline Overview](overview.md#entry-points)) — a
new framework-specific adapter should generally be inserted before the
generic [`LangChainToolAgentAdapter`](langchain-adapter.md) fallback if its
construction pattern could otherwise also match the generic one (`@tool`
functions passed to a recognized constructor name).

## 4. Honor the declared-vs-effective contract

Every adapter's `extract()` takes a `declared_only` flag. When `True`, the
adapter must derive identity using *only* what a developer explicitly wrote
(tool lists, direct couplings) — no harness defaults, no implicitly-granted
gates or containment. This is what makes
[`asm.requirements.diff()`](../governance/requirements-and-drift.md)
meaningful: it is the same mechanism the paper uses in Section 6.4 to show
that a review "limited to the declared tool surface" can miss capabilities
the resolved deployment actually has.

If your framework has no meaningful harness-supplied capabilities (a bare
LangChain agent, say), `declared_only=True` and `declared_only=False` can
simply produce the same identity — see
[`LangChainToolAgentAdapter`](langchain-adapter.md) for the minimal case.

## 5. Test against a real construction

Add a fixture under `tests/fixtures/` with a realistic (or literal, as with
`vacation_agent.py`) example of your framework's agent-construction
pattern, and assert the derived `.notation()` string matches what you'd
derive by hand using the [element inventory](../core-model/elements.md).
Follow the existing fixture+test pairing convention:

* `tests/fixtures/<name>.py` — the realistic source sample.
* `tests/test_<name>_extraction.py` (or a descriptively named file) —
  asserts `extract(fixture)` and, if your adapter has real
  declared-vs-effective divergence, `extract_declared(fixture)` too, plus
  any delegation/gating/containment invariants specific to your harness.

See [`tests/test_vacation_extraction.py`](deepagents-adapter.md#focused-tests)
for the most complete example of this pattern (formula-exact assertions,
delegation edges, gate/containment counts via the graph layer, and a
declared-vs-effective drift check).

## Validation

```bash
pytest -q tests/test_<your_new_fixture>_extraction.py
```

## Related pages

* [Extraction Pipeline Overview](overview.md) — the resolver/`Adapter` interface/`build_composite` machinery every adapter shares.
* [Classification](classification.md) — the fail-safe contract every adapter's tool classification must follow.
* [DeepAgents Adapter](deepagents-adapter.md), [LangChain Generic Adapter](langchain-adapter.md) — the two adapters shipped today, as concrete references.
