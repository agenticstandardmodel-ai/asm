"""
Adapter for the ``deepagents`` harness (``create_deep_agent``), modeling
the derivation worked through in Section 6 of the paper for the
vacation-planning example.

Harness capabilities modeled here, per the Deep Agents documentation cited
in the paper and Table 4 (the capability-to-element derivation table):

* ``write_todos`` (task tracking) → workflow state (``W_s``) on the
  top-level composite that owns the ``subagents=`` delegation.
* ``read_file`` / ``ls`` → ``R_t+F_s`` and ``write_file`` / ``edit_file`` →
  ``W_t+F_s``, on *every* deep-agent composite (main and sub-agents).
* A sandbox ``backend=`` additionally makes the file-system realization
  isolated (containment scope ``sandbox``) and contributes an ``execute``
  tool → ``L_t+C_e``, also contained. Without a recognized sandbox
  backend, the file-system couplings are still present (the harness always
  provides them) but uncontained, and no ``L_t+C_e`` capability exists.
* ``subagents=[...]`` → an ``A_2`` delegation relationship from the
  top-level composite to each sub-agent composite, plus one composite per
  sub-agent spec.
* ``interrupt_on={...}`` → a structural gate (``[gated]``) on any declared
  tool named as a key with a truthy value, wherever it is declared.
* The top-level agent's own response channel → ``C_t+E_x``, attached only
  to the top-level composite (Section 6.1: "We represent this outward
  surface as C_t+E_x even though it is supplied by the agent runtime
  rather than declared as a domain tool.").

Only the top-level composite carries ``W_s`` and the outward ``C_t+E_x``
in the paper's worked figure (Figure 10) even though the surrounding table
text says "each agent" for ``write_todos`` — this adapter follows the
figure (the authoritative rendering) since sub-agent results return
through the ``A_2`` relationship rather than a duplicated channel. Set
``workflow_state_on_subagents=True`` at construction time to follow the
table wording instead.
"""

from __future__ import annotations

import ast
from typing import Optional

from asm.extraction.adapters.base import Adapter
from asm.extraction.adapters.common import build_composite
from asm.extraction.ast_utils import (
    SymbolTable,
    attribute_call_bases,
    call_kwargs,
    call_name,
    find_calls,
    literal_value,
)
from asm.extraction.references import ReferenceResolver, ResolvedTool, SourceModule, unmodeled
from asm.extraction.capability import Capability
from asm.extraction.classify import (
    classify_operation,
    classify_substrate,
    resolve_operation,
)
from asm.identity import StructuralIdentity

HARNESS_FS_COUPLINGS = [("R_t", "F_s"), ("W_t", "F_s")]
HARNESS_EXECUTE_COUPLING = ("L_t", "C_e")


class DeepAgentsAdapter(Adapter):
    name = "deepagents"

    def __init__(self, workflow_state_on_subagents: bool = False):
        self.workflow_state_on_subagents = workflow_state_on_subagents

    def applies(self, tree: ast.Module, symtab: SymbolTable) -> bool:
        return bool(find_calls(tree, "create_deep_agent"))

    # ------------------------------------------------------------------
    def extract(
        self,
        tree: ast.Module,
        symtab: SymbolTable,
        source_name: Optional[str] = None,
        declared_only: bool = False,
        context: Optional[SourceModule] = None,
    ) -> StructuralIdentity:
        calls = find_calls(tree, "create_deep_agent")
        if not calls:
            raise ValueError("no create_deep_agent(...) call found")
        call = calls[0]
        kwargs = call_kwargs(call)
        module = context or SourceModule.from_tree(tree, display=source_name, path=source_name)
        resolver = ReferenceResolver(module)
        main_name = "main-agent"

        identity = StructuralIdentity(
            kind="declared" if declared_only else "effective", source=source_name
        )

        # interrupt_on is middleware/harness configuration, not part of the
        # explicit tool declaration — a declared-only derivation must not
        # see it (Section 6.4: gate configuration is invisible to a
        # derivation "restricted to that list").
        gated_tool_names: set[str] = set()
        if not declared_only and "interrupt_on" in kwargs:
            gated_tool_names, diags = resolver.approval_policy(kwargs["interrupt_on"], main_name)
            for d in diags:
                identity.note(d)

        sandboxed = self._detect_sandbox(kwargs.get("backend"), symtab)

        # Extra middleware on a deep agent can add capability or gates the
        # harness model here does not cover.
        if not declared_only and "middleware" in kwargs:
            mw = kwargs["middleware"]
            items = mw.elts if isinstance(mw, (ast.List, ast.Tuple)) else [mw]
            for item in items:
                identity.note(
                    unmodeled(main_name, "middleware", item, module, "middleware effect is not modeled; it may add capability or gates")
                )

        main_tools, diags = resolver.tool_list(kwargs.get("tools"), main_name)
        for d in diags:
            identity.note(d)

        subagent_specs: list[tuple[dict, Optional[ast.AST]]] = []
        if "subagents" in kwargs:
            for spec, tools_node in self._subagent_specs(kwargs["subagents"], module, main_name, identity):
                subagent_specs.append((spec, tools_node))

        main_caps = self._classify_tools(main_tools, main_name, gated_tool_names)
        main = build_composite(
            main_name,
            workflow_state=(not declared_only),
            sandbox_couplings=self._sandbox_block(sandboxed, declared_only),
            loose_harness_couplings=self._loose_block(sandboxed, declared_only),
            capabilities=main_caps,
            response_channel=not declared_only,
            input_boundary=True,
            metadata={"framework": "deepagents", "role": "main", "tools": [t.to_dict() for t in main_tools]},
        )
        identity.add(main)

        for spec, tools_node in subagent_specs:
            sub_name = spec.get("name") or f"subagent-{len(identity)}"
            sub_tools, diags = resolver.tool_list(tools_node, sub_name)
            for d in diags:
                identity.note(d)
            sub_caps = self._classify_tools(sub_tools, sub_name, gated_tool_names)
            sub = build_composite(
                sub_name,
                workflow_state=(self.workflow_state_on_subagents and not declared_only),
                sandbox_couplings=self._sandbox_block(sandboxed, declared_only),
                loose_harness_couplings=self._loose_block(sandboxed, declared_only),
                capabilities=sub_caps,
                response_channel=False,
                input_boundary=False,
                metadata={"framework": "deepagents", "role": "subagent", "tools": [t.to_dict() for t in sub_tools]},
            )
            identity.add(sub)
            if not declared_only:
                identity.delegate(main_name, sub_name)

        return identity

    @staticmethod
    def _subagent_specs(node: ast.AST, module: SourceModule, main_name: str, identity: StructuralIdentity):
        """Yield ``(spec_dict, tools_node)`` for each resolvable sub-agent
        dictionary spec. Anything else in ``subagents=`` is reported as an
        unresolved sub-agent instead of being dropped silently."""
        if isinstance(node, ast.Name) and isinstance(module.symtab.get(node.id), (ast.List, ast.Tuple)):
            node = module.symtab[node.id]
        if not isinstance(node, (ast.List, ast.Tuple)):
            identity.note(ReferenceResolver._diag(main_name, "subagent", node, module, "sub-agent list is not a literal list"))
            return
        for elt in node.elts:
            spec_node = elt
            if isinstance(elt, ast.Name):
                spec_node = module.symtab.get(elt.id)
            if isinstance(spec_node, ast.Dict):
                spec = literal_value(spec_node, module.symtab)
                tools_node = None
                for k, v in zip(spec_node.keys, spec_node.values):
                    if isinstance(k, ast.Constant) and k.value == "tools":
                        tools_node = v
                yield (spec if isinstance(spec, dict) else {}), tools_node
                continue
            identity.note(
                ReferenceResolver._diag(
                    main_name,
                    "subagent",
                    elt,
                    module,
                    "sub-agent is not a resolvable dictionary spec",
                )
            )

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _sandbox_block(sandboxed: bool, declared_only: bool):
        if declared_only or not sandboxed:
            return None
        return HARNESS_FS_COUPLINGS + [HARNESS_EXECUTE_COUPLING]

    @staticmethod
    def _loose_block(sandboxed: bool, declared_only: bool):
        if declared_only or sandboxed:
            return None
        return list(HARNESS_FS_COUPLINGS)

    @staticmethod
    def _detect_sandbox(backend_node, symtab: SymbolTable) -> bool:
        if backend_node is None:
            return False
        call = None
        if isinstance(backend_node, ast.Name):
            rhs = symtab.get(backend_node.id)
            if isinstance(rhs, ast.Call):
                call = rhs
        elif isinstance(backend_node, ast.Call):
            call = backend_node
        if call is None:
            return False
        fn = (call_name(call) or "")
        if "sandbox" in fn.lower():
            return True
        # also check constructor kwargs/args for a sandbox-shaped identifier
        return any("sandbox" in b.lower() for b in attribute_call_bases(call)) or any(
            isinstance(a, ast.Name) and "sandbox" in a.id.lower() for a in call.args
        )

    @staticmethod
    def _classify_tools(tools: list[ResolvedTool], agent_label, gated_tool_names) -> list[Capability]:
        caps = []
        for t in tools:
            info = t.info
            op_cls = resolve_operation(classify_operation(t.public_name, info.docstring))
            sub_symbol, sub_reason = classify_substrate(*info.substrate_hints)
            caps.append(
                Capability(
                    tool_name=t.public_name,
                    agent=agent_label,
                    operation=op_cls.operation,
                    substrate=sub_symbol,
                    gated=t.public_name in gated_tool_names,
                    origin="declared",
                    note=f"{op_cls.reason}; {sub_reason}",
                    confidence=op_cls.confidence,
                    reason=op_cls.reason,
                )
            )
        return caps
