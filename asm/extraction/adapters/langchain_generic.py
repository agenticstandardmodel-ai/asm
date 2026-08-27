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
compiled agent/graph, detected heuristically by name).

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
                    gated=False,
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
