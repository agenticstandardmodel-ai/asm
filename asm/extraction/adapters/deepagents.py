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
in the paper's worked figure (Figure 12) even though the surrounding table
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
    ) -> StructuralIdentity:
        calls = find_calls(tree, "create_deep_agent")
        if not calls:
            raise ValueError("no create_deep_agent(...) call found")
        call = calls[0]
        kwargs = call_kwargs(call)
        tool_infos = find_tool_functions(tree)

        # interrupt_on is middleware/harness configuration, not part of the
        # explicit tool declaration — a declared-only derivation must not
        # see it (Section 6.4: gate configuration is invisible to a
        # derivation "restricted to that list").
        gated_tool_names: set[str] = set()
        if not declared_only and "interrupt_on" in kwargs:
            interrupt_on = literal_value(kwargs["interrupt_on"], symtab) or {}
            gated_tool_names = {k for k, v in interrupt_on.items() if v}

        sandboxed = self._detect_sandbox(kwargs.get("backend"), symtab)

        main_tool_names = []
        if "tools" in kwargs:
            main_tool_names = literal_value(kwargs["tools"], symtab) or []

        subagent_specs: list[dict] = []
        if "subagents" in kwargs:
            refs = literal_value(kwargs["subagents"], symtab) or []
            for ref in refs:
                node = symtab.get(ref) if isinstance(ref, str) else None
                spec = literal_value(node, symtab) if node is not None else None
                if isinstance(spec, dict):
                    subagent_specs.append(spec)

        identity = StructuralIdentity(
            kind="declared" if declared_only else "effective", source=source_name
        )

        main_name = "main-agent"
        main_caps = self._classify_tools(main_tool_names, main_name, tool_infos, gated_tool_names)
        main = build_composite(
            main_name,
            workflow_state=(not declared_only),
            sandbox_couplings=self._sandbox_block(sandboxed, declared_only),
            loose_harness_couplings=self._loose_block(sandboxed, declared_only),
            capabilities=main_caps,
            response_channel=not declared_only,
            input_boundary=True,
            metadata={"framework": "deepagents", "role": "main"},
        )
        identity.add(main)

        for spec in subagent_specs:
            sub_name = spec.get("name") or f"subagent-{len(identity)}"
            sub_tool_names = spec.get("tools") or []
            sub_caps = self._classify_tools(sub_tool_names, sub_name, tool_infos, gated_tool_names)
            sub = build_composite(
                sub_name,
                workflow_state=(self.workflow_state_on_subagents and not declared_only),
                sandbox_couplings=self._sandbox_block(sandboxed, declared_only),
                loose_harness_couplings=self._loose_block(sandboxed, declared_only),
                capabilities=sub_caps,
                response_channel=False,
                input_boundary=False,
                metadata={"framework": "deepagents", "role": "subagent"},
            )
            identity.add(sub)
            if not declared_only:
                identity.delegate(main_name, sub_name)

        return identity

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
    def _classify_tools(tool_names, agent_label, tool_infos, gated_tool_names) -> list[Capability]:
        caps = []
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
                    agent=agent_label,
                    operation=operation,
                    substrate=sub_symbol,
                    gated=tname in gated_tool_names,
                    origin="declared",
                    note=f"{op_cls.reason}; {sub_reason}",
                    confidence=op_cls.confidence,
                    reason=op_cls.reason,
                )
            )
        return caps
