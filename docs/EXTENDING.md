# Adding a New Framework Adapter

`asm` is framework-independent by design (Section 3.2, "substrate
independence"): the twenty-element inventory and the notation are meant to
describe *any* agent construction, not just LangChain/`deepagents`. New
frameworks (a raw LangGraph `StateGraph`, CrewAI, AutoGen, OpenAI's Agents
SDK, a hand-rolled harness, ...) get support by adding an adapter — no
changes to the core model are needed.

For the existing adapters' exact supported patterns and known gaps, including
capability-granting middleware, see [coverage and limitations](LIMITATIONS.md).
For end-user integration rather than adapter implementation, start with the
[Python API guide](PYTHON_API.md).

## 1. Subclass `Adapter`

```python
from asm.extraction.adapters.base import Adapter
from asm.identity import StructuralIdentity

class MyFrameworkAdapter(Adapter):
    name = "my-framework"

    def applies(self, tree, symtab) -> bool:
        # cheap static check: does this source construct my framework's
        # agent object? (e.g. a call to a known factory function)
        ...

    def extract(self, tree, symtab, source_name=None, declared_only=False, context=None) -> StructuralIdentity:
        # 0. context is the entry SourceModule; ReferenceResolver(context)
        #    resolves tool lists across local imports and returns
        #    diagnostics. Record them with identity.note(...) so callers
        #    see what was not resolved. (context is optional; adapters
        #    without the parameter keep working in single-file mode.)
        # 1. find the declared tool/capability list(s) via asm.extraction.ast_utils
        # 2. classify each with asm.extraction.classify.classify_operation /
        #    classify_substrate (or your own domain-specific rules), then pass
        #    the result through classify.resolve_operation — see below
        # 3. add any capabilities YOUR harness implicitly supplies, when
        #    declared_only is False (see DeepAgentsAdapter for the pattern)
        # 4. assemble Composite objects with asm.extraction.adapters.common.build_composite
        ...
```

### Classifying operations: the fail-safe contract

`classify_operation()` returns `operation=None` when it recognizes nothing.
Adapters **must not** substitute a default themselves — route the result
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

Two invariants apply to the tools an adapter resolves. They reduce the risk of
understating a tool's operation; they do not guarantee complete extraction of
tools, middleware, or deployment capabilities:

* **An unrecognized tool never becomes a read.** `resolve_operation()`
  applies `FAIL_SAFE_OPERATION` (`W_t`, the most capable operation) and
  marks the row `confidence="none"`. Defaulting to `R_t` instead would let
  an unknown tool masquerade as the least-privileged element.
* **An unrecognized tool never disappears.** `build_composite()` skips rows
  with `operation=None`, which is correct only for genuine pure-state and
  delegation rows. An unclassified *tool* reaching that branch is silently
  dropped from the formula — resolve it first.

Always propagate `confidence` and `reason` onto the `Capability`.
`build_composite()` collects every non-`high` row into
`composite.metadata["review"]`, which is what `asm extract` and `asm diff`
print as their `NEEDS REVIEW` section. An adapter that drops these fields
produces an identity that looks more certain than it is.

## 2. Register it

```python
from asm.extraction.resolver import ADAPTERS
from my_package.adapter import MyFrameworkAdapter

ADAPTERS.insert(0, MyFrameworkAdapter())  # order matters: specific adapters first
```

or pass it explicitly per call:

```python
from asm.extraction import extract_from_source
extract_from_source("agent.py", adapters=[MyFrameworkAdapter()])
```

## 3. The declared-vs-effective contract

Every adapter's `extract()` takes a `declared_only` flag. When `True`, the
adapter must derive identity using *only* what a developer explicitly
wrote (tool lists, direct couplings) — no harness defaults, no
implicitly-granted gates or containment. This is what makes
`asm.requirements.diff()` meaningful: it is the same mechanism the paper
uses in Section 6.4 to show that a review "limited to the declared tool
surface" can miss capabilities the resolved deployment actually has.

If your framework has no meaningful harness-supplied capabilities,
`declared_only=True` and `declared_only=False` can simply produce the
same identity. But check before assuming this is your case:
`LangChainToolAgentAdapter` looked like the minimal, harness-free example
until it turned out `create_agent`'s `middleware=[...]` argument *is* a
harness surface — `HumanInTheLoopMiddleware(interrupt_on={...})` gates a
tool exactly the way `DeepAgentsAdapter`'s `interrupt_on` does, and until
that was resolved, a gated tool extracted identically to an ungated one.
Any constructor argument beyond the tool list is worth asking "does this
change what's actually reachable?" before deciding declared and effective
coincide.

## 4. Test against a real construction

Add a fixture under `tests/fixtures/` with a realistic (or literal, as
with `vacation_agent.py`) example of your framework's agent-construction
pattern, and assert the derived `.notation()` string matches what you'd
derive by hand using the element inventory in `docs/ELEMENTS.md`.
