"""
Framework-independent fallback adapter for the common LangChain pattern:
functions decorated with ``@tool`` passed to *some* agent/executor
constructor (``langchain.agents.create_agent`` — the current, non-deprecated
constructor as of LangChain 1.x — plus the older ``AgentExecutor``,
``create_react_agent``, ``create_tool_calling_agent``, a LangGraph
supervisor helper, ...).

This is intentionally the least framework-specific adapter — it has no
knowledge of a particular harness's implicitly-supplied capabilities, so
its declared and effective identities coincide unless the tool list itself
contains framework-recognizable delegation (e.g. a tool that wraps another
compiled agent/graph, detected heuristically by name), or the constructor
call carries a ``middleware=[...]`` argument that gates specific tools —
see ``GATING_MIDDLEWARE_NAMES`` below.

It exists so that "any LangChain-specific agent implementation" has a
baseline extractor even before a dedicated adapter (like
:class:`~asm.extraction.adapters.deepagents.DeepAgentsAdapter`) is written
for its harness — new frameworks get their own adapter by subclassing
:class:`~asm.extraction.adapters.base.Adapter` rather than by extending
this one.
"""

from __future__ import annotations

import ast
from typing import Optional

from asm.extraction.adapters.base import Adapter
from asm.extraction.adapters.common import build_composite
from asm.extraction.ast_utils import (
    SymbolTable,
    call_kwargs,
    call_name,
    find_tool_functions,
    literal_value,
)
from asm.extraction.capability import Capability
from asm.extraction.classify import (
    classify_operation,
    classify_substrate,
    resolve_operation,
)
from asm.identity import StructuralIdentity

AGENT_CONSTRUCTOR_NAMES = {
    # langchain.agents.create_agent — current as of LangChain 1.x. langgraph's
    # own create_react_agent is formally @deprecated in favor of this (its
    # deprecation message says so directly: "create_react_agent has been
    # moved to `langchain.agents`. Please update your import to `from
    # langchain.agents import create_agent`"). Both are recognized: plenty
    # of real code still uses the deprecated-but-functional older one.
    "create_agent",
    "AgentExecutor",
    "create_react_agent",
    "create_tool_calling_agent",
    "create_openai_tools_agent",
    "create_structured_chat_agent",
    "initialize_agent",
    "create_supervisor",
}

# LangChain 1.x middleware classes that gate specific tools behind human
# approval — langchain.agents.middleware.HumanInTheLoopMiddleware is the
# native mechanism, and its interrupt_on={tool_name: bool | InterruptOnConfig}
# convention is *the same name and shape* asm.extraction.adapters.deepagents
# already resolves for DeepAgents' own interrupt_on gating. A create_agent()
# call carrying this middleware gates a tool exactly the way a DeepAgents
# harness does — this adapter used to have no idea, so an agent built with
# create_agent(tools=[send_wire_transfer], middleware=[HumanInTheLoopMiddleware(
# interrupt_on={"send_wire_transfer": True})]) extracted identical declared
# and effective identity: the gate was completely invisible. Only
# HumanInTheLoopMiddleware is recognized today; other LangChain 1.x
# middleware that grants capability rather than gating it (e.g.
# ShellToolMiddleware effectively adds C_e, FilesystemFileSearchMiddleware
# effectively adds F_s) is a known, separate follow-up — see
# docs/EXTENDING.md.
GATING_MIDDLEWARE_NAMES = {"HumanInTheLoopMiddleware"}


class LangChainToolAgentAdapter(Adapter):
    name = "langchain-generic"

    def applies(self, tree: ast.Module, symtab: SymbolTable) -> bool:
        if not find_tool_functions(tree):
            return False
        return bool(self._find_constructor_call(tree))

    def extract(
        self,
        tree: ast.Module,
        symtab: SymbolTable,
        source_name: Optional[str] = None,
        declared_only: bool = False,
    ) -> StructuralIdentity:
        call = self._find_constructor_call(tree)
        if call is None:
            raise ValueError("no recognized LangChain agent constructor call found")

        tool_infos = find_tool_functions(tree)
        tool_names = self._resolve_tools(call, symtab)
        # Gating is harness/middleware-supplied, exactly like DeepAgents'
        # interrupt_on — it must not appear in the declared identity, or
        # there would be nothing for requirements.diff() to catch.
        gated_tool_names = set() if declared_only else self._resolve_gated_tools(call, symtab)

        caps: list[Capability] = []
        for tname in tool_names:
            if not isinstance(tname, str):
                continue
            info = tool_infos.get(tname)
            op_cls = resolve_operation(
                classify_operation(tname, info.docstring if info else "")
            )
            sub_symbol, sub_reason = classify_substrate(*(info.substrate_hints if info else []))
            operation = op_cls.operation
            caps.append(
                Capability(
                    tool_name=tname,
                    agent="agent",
                    operation=operation,
                    substrate=sub_symbol,
                    gated=tname in gated_tool_names,
                    origin="declared",
                    note=f"{op_cls.reason}; {sub_reason}",
                    confidence=op_cls.confidence,
                    reason=op_cls.reason,
                )
            )

        composite = build_composite(
            "agent",
            capabilities=caps,
            response_channel=True,
            input_boundary=True,
            metadata={"framework": "langchain", "constructor": call_name(call)},
        )
        identity = StructuralIdentity(
            kind="declared" if declared_only else "effective", source=source_name
        )
        identity.add(composite)
        return identity

    # ------------------------------------------------------------------
    @staticmethod
    def _find_constructor_call(tree: ast.Module) -> Optional[ast.Call]:
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and call_name(node) in AGENT_CONSTRUCTOR_NAMES:
                return node
        return None

    @staticmethod
    def _resolve_tools(call: ast.Call, symtab: SymbolTable) -> list:
        kwargs = call_kwargs(call)
        node = kwargs.get("tools")
        if node is None and call.args:
            # some constructors take (model, tools) or (tools,) positionally;
            # prefer an explicit list/tuple literal over a bare Name so we
            # don't mistake a positional `model` argument for the tool list.
            list_args = [a for a in call.args if isinstance(a, (ast.List, ast.Tuple))]
            if list_args:
                node = list_args[0]
            else:
                name_args = [a for a in call.args if isinstance(a, ast.Name)]
                node = name_args[-1] if name_args else None
        if node is None:
            return []
        return literal_value(node, symtab) or []

    @staticmethod
    def _resolve_gated_tools(call: ast.Call, symtab: SymbolTable) -> set:
        """Tool names gated by a ``HumanInTheLoopMiddleware(interrupt_on=...)``
        entry in this constructor's ``middleware=[...]`` list.

        Mirrors ``DeepAgentsAdapter``'s own interrupt_on resolution exactly
        (``literal_value(...) or {}``, then keep keys whose value resolved
        truthy) for the same reason: ``True`` and a populated
        ``InterruptOnConfig``-shaped dict both resolve truthy, ``False``
        does not. A dynamically built ``interrupt_on`` dict (e.g. computed
        by a function call rather than written as a literal) resolves each
        value to ``None`` and is therefore *not* marked gated — this can
        understate protection that's actually there, the same known,
        accepted tradeoff ``DeepAgentsAdapter`` already makes for the
        identical pattern. Static analysis over dynamically constructed
        config is a hard problem in general; this adapter's job is to
        never claim a gate exists that a human can't also see directly in
        the literal source, not to fully evaluate arbitrary Python.
        """
        kwargs = call_kwargs(call)
        middleware_node = kwargs.get("middleware")
        # middleware=MY_MIDDLEWARE (a module-level list, not written inline)
        # is exactly as common a style as tools=MY_TOOLS, which
        # _resolve_tools already handles via literal_value's symtab lookup
        # -- this needs the same one-level indirection, resolved by hand
        # here since we need the actual Call nodes back, not literal_value's
        # flattened values.
        if isinstance(middleware_node, ast.Name):
            middleware_node = symtab.get(middleware_node.id)
        if not isinstance(middleware_node, (ast.List, ast.Tuple)):
            return set()

        gated: set = set()
        for item in middleware_node.elts:
            # Same indirection, one level down: middleware=[APPROVAL_GATE]
            # where APPROVAL_GATE = HumanInTheLoopMiddleware(...) was
            # assigned separately.
            if isinstance(item, ast.Name):
                item = symtab.get(item.id)
            if not (isinstance(item, ast.Call) and call_name(item) in GATING_MIDDLEWARE_NAMES):
                continue
            item_kwargs = call_kwargs(item)
            interrupt_on_node = item_kwargs.get("interrupt_on")
            if interrupt_on_node is None and item.args:
                interrupt_on_node = item.args[0]
            if interrupt_on_node is None:
                continue
            interrupt_on = literal_value(interrupt_on_node, symtab) or {}
            gated |= {k for k, v in interrupt_on.items() if v}
        return gated
