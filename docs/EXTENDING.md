# Adding a New Framework Adapter

`asm` is framework-independent by design (Section 3.2, "substrate
independence"): the twenty-element inventory and the notation are meant to
describe *any* agent construction, not just LangChain/`deepagents`. New
frameworks (a raw LangGraph `StateGraph`, CrewAI, AutoGen, OpenAI's Agents
SDK, a hand-rolled harness, ...) get support by adding an adapter — no
changes to the core model are needed.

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

    def extract(self, tree, symtab, source_name=None, declared_only=False) -> StructuralIdentity:
        # 1. find the declared tool/capability list(s) via asm.extraction.ast_utils
        # 2. classify each with asm.extraction.classify.classify_operation /
        #    classify_substrate (or your own domain-specific rules)
        # 3. add any capabilities YOUR harness implicitly supplies, when
        #    declared_only is False (see DeepAgentsAdapter for the pattern)
        # 4. assemble Composite objects with asm.extraction.adapters.common.build_composite
        ...
```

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

If your framework has no meaningful harness-supplied capabilities (a bare
LangChain agent, say), `declared_only=True` and `declared_only=False` can
simply produce the same identity — see
`LangChainToolAgentAdapter` for the minimal case.

## 4. Test against a real construction

Add a fixture under `tests/fixtures/` with a realistic (or literal, as
with `vacation_agent.py`) example of your framework's agent-construction
pattern, and assert the derived `.notation()` string matches what you'd
derive by hand using the element inventory in `docs/ELEMENTS.md`.
