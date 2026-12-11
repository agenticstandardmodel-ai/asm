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
)
from asm.extraction.references import ReferenceResolver, SourceModule, unmodeled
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


# Where each constructor takes its tool list positionally, when it is not
# passed as ``tools=``. Constructors absent from this map take tools by
# keyword only (``AgentExecutor`` is a pydantic model; ``create_supervisor``
# takes its sub-agents, not tools, as the first positional argument).
TOOLS_POSITION = {
    "create_agent": 1,
    "create_react_agent": 1,
    "create_tool_calling_agent": 1,
    "create_openai_tools_agent": 1,
    "create_structured_chat_agent": 1,
    "initialize_agent": 0,
}


class LangChainToolAgentAdapter(Adapter):
    name = "langchain-generic"

    def applies(self, tree: ast.Module, symtab: SymbolTable) -> bool:
        # Recognizing the constructor is separate from resolving its tools:
        # a constructor whose tools live in another file is still a
        # LangChain agent, and an unresolved tool is reported rather than
        # making the whole construction unrecognizable.
        return bool(self._find_constructor_call(tree))

    def extract(
        self,
        tree: ast.Module,
        symtab: SymbolTable,
        source_name: Optional[str] = None,
        declared_only: bool = False,
        context: Optional[SourceModule] = None,
    ) -> StructuralIdentity:
        call = self._find_constructor_call(tree)
        if call is None:
            raise ValueError("no recognized LangChain agent constructor call found")

        composite_name = "agent"
        module = context or SourceModule.from_tree(tree, display=source_name, path=source_name)
        resolver = ReferenceResolver(module)
        identity = StructuralIdentity(
            kind="declared" if declared_only else "effective", source=source_name
        )

        tools_node, spread = self._tools_argument(call)
        tools, diags = resolver.tool_list(tools_node, composite_name)
        if tools_node is None and spread is not None:
            diags.append(
                ReferenceResolver._diag(
                    composite_name,
                    "tools",
                    spread,
                    module,
                    "tools may be supplied through a ** keyword spread",
                )
            )
        for d in diags:
            identity.note(d)

        # Gating is harness/middleware-supplied, exactly like DeepAgents'
        # interrupt_on. It must not appear in the declared identity, or
        # there would be nothing for requirements.diff() to catch.
        gated_tool_names: set = set()
        if not declared_only:
            gated_tool_names = self._resolve_gated_tools(call, symtab, resolver, identity, composite_name)
            if spread is not None and "middleware" not in call_kwargs(call):
                identity.note(
                    unmodeled(
                        composite_name,
                        "middleware",
                        spread,
                        module,
                        "middleware may be supplied through a ** keyword spread",
                    )
                )
            if call_name(call) == "create_supervisor":
                agents = call_kwargs(call).get("agents") or (call.args[0] if call.args else None)
                if agents is not None:
                    identity.note(
                        unmodeled(
                            composite_name,
                            "subagent",
                            agents,
                            module,
                            "supervised agents are not modeled by the generic adapter",
                        )
                    )

        caps: list[Capability] = []
        for t in tools:
            info = t.info
            op_cls = resolve_operation(classify_operation(t.public_name, info.docstring))
            sub_symbol, sub_reason = classify_substrate(*info.substrate_hints)
            caps.append(
                Capability(
                    tool_name=t.public_name,
                    agent=composite_name,
                    operation=op_cls.operation,
                    substrate=sub_symbol,
                    # Approval keys match the public tool name, never the
                    # Python binding, so an alias cannot drop a gate.
                    gated=t.public_name in gated_tool_names,
                    origin="declared",
                    note=f"{op_cls.reason}; {sub_reason}",
                    confidence=op_cls.confidence,
                    reason=op_cls.reason,
                )
            )

        composite = build_composite(
            composite_name,
            capabilities=caps,
            response_channel=True,
            input_boundary=True,
            metadata={
                "framework": "langchain",
                "constructor": call_name(call),
                "tools": [t.to_dict() for t in tools],
            },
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
    def _tools_argument(call: ast.Call) -> tuple[Optional[ast.AST], Optional[ast.AST]]:
        """The tool-list argument node (or None when absent) and the first
        ``**`` keyword spread, if any."""
        spread = next((kw.value for kw in call.keywords if kw.arg is None), None)
        kwargs = call_kwargs(call)
        if "tools" in kwargs:
            return kwargs["tools"], spread
        pos = TOOLS_POSITION.get(call_name(call) or "")
        if pos is not None and len(call.args) > pos and not any(
            isinstance(a, ast.Starred) for a in call.args[: pos + 1]
        ):
            return call.args[pos], spread
        return None, spread

    @staticmethod
    def _resolve_gated_tools(
        call: ast.Call,
        symtab: SymbolTable,
        resolver: ReferenceResolver,
        identity: StructuralIdentity,
        composite_name: str,
    ) -> set:
        """Tool names gated by a ``HumanInTheLoopMiddleware(interrupt_on=...)``
        entry in this constructor's ``middleware=[...]`` list.

        Uses :meth:`ReferenceResolver.approval_policy`, shared with
        ``DeepAgentsAdapter``: ``True`` and a populated
        ``InterruptOnConfig``-shaped literal dict gate, ``False`` does not.
        A dynamically built or conditional policy is not marked gated, and
        it is recorded as an unresolved diagnostic so the identity reports
        itself incomplete. This adapter never claims a gate a human cannot
        also see in the literal source, and never hides that it could not
        tell.
        """
        kwargs = call_kwargs(call)
        middleware_node = kwargs.get("middleware")
        # middleware=MY_MIDDLEWARE (a module-level list, not written inline)
        # is exactly as common a style as tools=MY_TOOLS -- this needs the same one-level indirection, resolved by hand
        # here since we need the actual Call nodes back, not literal_value's
        # flattened values.
        module = resolver.entry
        if middleware_node is None:
            return set()
        original = middleware_node
        if isinstance(middleware_node, ast.Name):
            middleware_node = symtab.get(middleware_node.id)
        if not isinstance(middleware_node, (ast.List, ast.Tuple)):
            identity.note(
                unmodeled(composite_name, "middleware", original, module, "middleware list is not a literal list")
            )
            return set()

        gated: set = set()
        for item in middleware_node.elts:
            original_item = item
            # Same indirection, one level down: middleware=[APPROVAL_GATE]
            # where APPROVAL_GATE = HumanInTheLoopMiddleware(...) was
            # assigned separately.
            if isinstance(item, ast.Name):
                item = symtab.get(item.id)
            if not (isinstance(item, ast.Call) and call_name(item) in GATING_MIDDLEWARE_NAMES):
                # Middleware can add tools, gates, or state that ASM does
                # not model. Say so in the effective view instead of
                # implying the formula covers it.
                identity.note(
                    unmodeled(
                        composite_name,
                        "middleware",
                        original_item,
                        module,
                        "middleware effect is not modeled; it may add capability or gates",
                    )
                )
                continue
            item_kwargs = call_kwargs(item)
            interrupt_on_node = item_kwargs.get("interrupt_on")
            if interrupt_on_node is None and item.args:
                interrupt_on_node = item.args[0]
            if interrupt_on_node is None:
                continue
            names, diags = resolver.approval_policy(interrupt_on_node, composite_name)
            for d in diags:
                identity.note(d)
            gated |= names
        return gated
