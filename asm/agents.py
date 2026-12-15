"""Partial ASM identities for source-level agent construction definitions.

This file-level catalogue does not establish that a definition is invoked or
that mutually exclusive construction sites coexist. It reads Python syntax;
it never imports, calls, or supplies runtime parameters to the application.
"""

from __future__ import annotations

import ast
import copy
from dataclasses import dataclass, field
from pathlib import Path

from asm.boundary import InputBoundary
from asm.coverage import Diagnostic, UNMODELED, UNRESOLVED
from asm.configuration import UNKNOWN, bind_parameters, binding_evidence, invalidate_configuration, known_value, merge_configuration_uncertainty, validate_bindings
from asm.extraction.adapters.common import build_composite
from asm.extraction.capability import Capability
from asm.extraction.references import MAX_DEPTH, SourceModule, default_root
from asm.identity import StructuralIdentity
from asm.snapshot.source import CONSTRUCTORS, STATE_GRAPHS, _Builder

_TRY_TYPES = (ast.Try,) + ((ast.TryStar,) if hasattr(ast, "TryStar") else ())


@dataclass
class AgentDefinition:
    id: str
    path: str
    line: int
    qualname: str
    constructor: str
    framework: str
    conditional: bool
    context: tuple[str, ...]
    identity: StructuralIdentity
    evidence: list[dict] = field(default_factory=list)
    coverage: list[dict] = field(default_factory=list)
    runtime_reachability: str = "not_assessed"
    configuration: dict = field(default_factory=dict)

    @property
    def complete(self) -> bool:
        return self.identity.complete

    @property
    def formula_status(self) -> str:
        # Richness and completeness are independent: a known empty tool list
        # can produce a complete core-only definition.
        enriched = bool(self.identity.delegations) or any(
            composite.metadata.get("tools") for composite in self.identity
        )
        return ("complete" if self.complete else "partial") if enriched else "core_only"

    def to_dict(self) -> dict:
        return {
            "id": self.id, "path": self.path, "line": self.line,
            "qualname": self.qualname, "constructor": self.constructor,
            "framework": self.framework, "conditional": self.conditional,
            "context": list(self.context), "runtime_reachability": self.runtime_reachability,
            "formula_status": self.formula_status, "complete": self.complete,
            "identity": self.identity.to_dict(), "evidence": self.evidence,
            "coverage": self.coverage,
            "configuration": self.configuration,
        }


@dataclass
class AgentAnalysis:
    source: str
    root: Path
    definitions: list[AgentDefinition] = field(default_factory=list)
    diagnostics: list[Diagnostic] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return bool(self.definitions) and not self.diagnostics and all(d.complete for d in self.definitions)

    def to_dict(self) -> dict:
        return {
            "schema_version": "1", "scope": "agent_definitions", "source": self.source,
            "definitions": [definition.to_dict() for definition in self.definitions],
            "coverage": {"complete": self.complete,
                         "diagnostics": [diagnostic.to_dict() for diagnostic in self.diagnostics]},
        }


def _view(scope: SourceModule) -> SourceModule:
    """Make a persistent binding view, retaining the original AST witnesses."""
    result = copy.copy(scope)
    result.symtab = dict(scope.symtab)
    result.imports = dict(scope.imports)
    result.agent_values = dict(getattr(scope, "agent_values", {}))
    result.snapshot_local_names = set(getattr(scope, "snapshot_local_names", set()))
    result.snapshot_initializers = list(getattr(scope, "snapshot_initializers", []))
    result.agent_binding_failures = dict(getattr(scope, "agent_binding_failures", {}))
    result.snapshot_effect_nodes = None
    return result


def _names(target: ast.AST) -> set[str]:
    names = {n.id for n in ast.walk(target) if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del))}
    for node in ast.walk(target):
        if isinstance(node, (ast.MatchAs, ast.MatchStar)) and node.name:
            names.add(node.name)
        elif isinstance(node, ast.MatchMapping) and node.rest:
            names.add(node.rest)
    return names


def _unknown(scope: SourceModule, names: set[str]) -> SourceModule:
    result = _view(scope)
    for name in names:
        result.symtab[name] = ast.Name(id="<unresolved-definition-binding>")
        result.imports.pop(name, None)
        result.agent_values.pop(name, None)
        result.snapshot_local_names.add(name)
    return result


class _DefinitionBuilder(_Builder):
    """Reuse strict source recognizers with assignment-time binding origins."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.qualified_taints: set[str] = set()
        self.tool_references: dict[str, list[dict]] = {}
        self.tool_effects: dict[str, object] = {}

    def _resolve(self, node, mod, depth=0, seen=None):
        captured = getattr(mod, "agent_values", {}).get(node.id) if isinstance(node, ast.Name) else None
        if captured is not None:
            if depth > MAX_DEPTH:
                return None, mod
            value, origin = captured
            return self._resolve(value, origin, depth + 1, seen)
        value, origin = super()._resolve(node, mod, depth, seen)
        if isinstance(value, ast.IfExp):
            test = known_value(self, value.test, origin)
            if test is not UNKNOWN:
                return self._resolve(value.body if test else value.orelse, origin, depth + 1, seen)
        if isinstance(value, ast.Call):
            from asm.tool_bindings import resolve_tool_factory
            binding = resolve_tool_factory(self, value, origin, depth=depth)
            if binding is not None and binding.single is not None:
                return binding.single.function, binding.single.scope
        return value, origin

    def _literal(self, node, mod):
        value = known_value(self, node, mod)
        return super()._literal(node, mod) if value is UNKNOWN else value

    def _qualified(self, node, mod, depth=0, seen=None):
        captured = getattr(mod, "agent_values", {}).get(node.id) if isinstance(node, ast.Name) else None
        if captured is not None:
            if depth > MAX_DEPTH:
                return None
            value, origin = captured
            qualified = self._qualified(value, origin, depth + 1, seen)
        else:
            qualified = super()._qualified(node, mod, depth, seen)
        if qualified and any(qualified == item or qualified.startswith(item + ".") for item in self.qualified_taints):
            return None
        return qualified

    def _function_scope(self, function, mod):
        # Function globals and closure cells are looked up when called, not
        # frozen when the definition is encountered. If a surrounding binding
        # can change later, retaining its earlier value would invent a model
        # constructor or a concrete Path receiver.
        later = set()
        for node in self._body_nodes(mod.tree.body):
            if getattr(node, "lineno", 0) <= function.lineno:
                continue
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Delete)):
                later.update(_names(node))
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                imported = SourceModule.from_tree(ast.Module(body=[node], type_ignores=[]))
                later.update(imported.imports)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                later.add(node.name)
            elif isinstance(node, (ast.Global, ast.Nonlocal)):
                later.update(node.names)
        return super()._function_scope(function, _unknown(mod, later))

    def taint_attributes(self, statement, scope):
        for node in self._body_nodes([statement]):
            if isinstance(node, ast.Call) and len(node.args) >= 2:
                builtin = node.func.id if isinstance(node.func, ast.Name) else self._qualified(node.func, scope)
                if builtin in {"setattr", "delattr", "builtins.setattr", "builtins.delattr"}:
                    receiver = self._qualified(node.args[0], scope)
                    if receiver and receiver.startswith("pathlib."):
                        self.qualified_taints.add(receiver)
        if not isinstance(statement, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Delete)):
            return
        targets = (statement.targets if isinstance(statement, (ast.Assign, ast.Delete))
                   else [statement.target])
        for target in targets:
            for node in ast.walk(target):
                if not isinstance(node, ast.Attribute) or not isinstance(node.ctx, (ast.Store, ast.Del)):
                    continue
                receiver = self._qualified(node.value, scope)
                if receiver:
                    # A patched Path method changes the exact type contract
                    # used by the source-effect proof, including aliased types.
                    taint = receiver if receiver.startswith("pathlib.") else receiver + "." + node.attr
                    self.qualified_taints.add(taint)

    def _tools(self, expression, mod, owner, policy, policy_complete, call_ev,
               incomplete=False, policy_details=None):
        entries, _ = self._sequence(expression, mod) if expression is not None else ([], True)
        references = []
        for entry, origin in entries:
            name = entry.id if isinstance(entry, ast.Name) else entry.attr if isinstance(entry, ast.Attribute) else None
            if name:
                function, defining_scope = self._resolve(entry, origin)
                binding_evidence = (self._ev(defining_scope, function)
                                    if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)) else [])
                reference = {"name": name, "status": "unresolved", "basis": "source_argument",
                             "evidence_ids": self._ev(origin, entry), "_binding_evidence": binding_evidence}
                binding = getattr(defining_scope, "agent_tool_binding", None)
                if binding is not None:
                    reference["binding"] = binding
                    reference["evidence_ids"] = sorted(set(reference["evidence_ids"] + binding["evidence_ids"]))
                failure = getattr(origin, "agent_binding_failures", {}).get(name)
                if failure:
                    reference["unresolved_reason"] = failure["reason"]
                    reference["evidence_ids"] = sorted(set(reference["evidence_ids"] + failure["evidence_ids"]))
                references.append(reference)
        super()._tools(expression, mod, owner, policy, policy_complete, call_ev,
                       incomplete=incomplete, policy_details=policy_details)
        resolved = [node for key, node in self.nodes.items()
                    if key.startswith(owner + ":tool:") and node["kind"] == "tool"]
        for reference in references:
            binding = set(reference.pop("_binding_evidence"))
            matches = [node for node in resolved if binding.intersection(node["evidence_ids"])]
            if len(matches) == 1:
                reference["status"] = "resolved"
                reference["public_name"] = matches[0]["attributes"]["public_name"]
                for reason in reference.get("binding", {}).get("unknowns", []):
                    self._gap(matches[0]["id"], "configuration", reason, reference["evidence_ids"])
            elif reference.get("unresolved_reason"):
                self._gap(owner, "tools", reference["unresolved_reason"], reference["evidence_ids"])
        self.tool_references[owner] = references

    def _mutable(self, expression, mod):
        if super()._mutable(expression, mod):
            return True
        target, target_mod = self._resolve(expression, mod)
        # Captured aliases resolve in the view preceding their assignment.
        # Retain the ordinary recognizer's conservative reassignment guard in
        # the current lexical scope as well as in that earlier origin.
        for name in getattr(mod, "agent_values", {}):
            value, origin = self._resolve(ast.Name(id=name), mod)
            if value is not target or origin.path != target_mod.path:
                continue
            writes = sum(
                name in _names(statement)
                for statement in mod.tree.body
                if isinstance(statement, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Delete))
            )
            if writes > 1:
                return True
        return False

    def _effects(self, function, mod, tool_id):
        from asm.source_effects import collect_tool_effects

        effects = collect_tool_effects(self, function, mod)
        self.tool_effects[tool_id] = effects
        if effects.sites or effects.complete:
            self.coverage[:] = [row for row in self.coverage if not (
                row["subject"] == tool_id and row["reason"] == "HEURISTIC_OPERATION_REQUIRES_REVIEW")]
        for number, site in enumerate(effects.sites, 1):
            target = f"{tool_id}:source-filesystem:{number}"
            witnesses = site["evidence_ids"] + [ref for condition in site["conditions"] for ref in condition["evidence_ids"]]
            self._node(target, "state_target", "source filesystem", {"kind": "filesystem"}, witnesses)
            self._edge(tool_id, target, "may_read" if site["operation"] == "R_t" else "may_write",
                       witnesses, attrs=site)
        self._cover(tool_id, "effects", "complete" if effects.complete else "unknown",
                    "BOUNDED_SOURCE_EFFECTS_ANALYZED" if effects.complete else "UNRESOLVED_EFFECTS_REMAIN",
                    self._ev(mod, function))
        for reason in sorted(effects.unknowns):
            self._gap(tool_id, "effects", reason, self._ev(mod, function))
        if not effects.sites and not effects.complete:
            self._gap(tool_id, "effects", "HEURISTIC_SUBSTRATE_REQUIRES_REVIEW", self._ev(mod, function))


class _Walker:
    """Walk definition syntax with separate views for branches and call sites."""

    def __init__(self, builder, on_call, on_scope):
        self.builder = builder
        self.on_call = on_call
        self.on_scope = on_scope

    def function_scope(self, function, parent):
        # _function_scope supplies the complete lexical-local set, including
        # future assignments, parameters, imports, global and nonlocal names.
        scope = self.builder._function_scope(function, parent)
        local_names = set(scope.snapshot_local_names)
        scope = _unknown(scope, local_names)
        scope.agent_values = {}
        scope.snapshot_factory = True
        scope.snapshot_initializers = []
        scope.snapshot_effect_nodes = None
        return scope

    def expression(self, node, scope, qualname, context, ancestors):
        if node is None:
            return
        walrus_names = {part.target.id for part in ast.walk(node) if isinstance(part, ast.NamedExpr)}
        if walrus_names:
            scope = _unknown(scope, walrus_names)
        if isinstance(node, ast.Lambda):
            local = self.function_scope(ast.FunctionDef(
                name="<lambda>", args=node.args, body=[ast.Return(value=node.body)],
                decorator_list=[], lineno=node.lineno), scope)
            self.expression(node.body, local, qualname + ".<lambda>", context + (f"lambda@{node.lineno}",), ancestors + (scope,))
            return
        if isinstance(node, ast.IfExp):
            value = known_value(self.builder, node.test, scope)
            if value is not UNKNOWN:
                self.expression(node.body if value else node.orelse, scope, qualname, context, ancestors)
                return
        if isinstance(node, ast.BoolOp):
            active = context
            for index, value in enumerate(node.values):
                self.expression(value, scope, qualname, active, ancestors)
                truth = known_value(self.builder, value, scope)
                if truth is not UNKNOWN and bool(truth) != isinstance(node.op, ast.And):
                    break
                if truth is UNKNOWN:
                    active += (f"bool:{type(node.op).__name__.lower()}@{node.lineno}:{index}",)
            return
        if isinstance(node, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            local = _view(scope)
            marker = context + (f"comprehension@{node.lineno}",)
            for generator in node.generators:
                self.expression(generator.iter, local, qualname, marker, ancestors)
                local = _unknown(local, _names(generator.target))
                for condition in generator.ifs:
                    self.expression(condition, local, qualname, marker, ancestors)
            for value in ([node.key, node.value] if isinstance(node, ast.DictComp) else [node.elt]):
                self.expression(value, local, qualname, marker, ancestors)
            return
        if isinstance(node, ast.Call):
            self.on_call(node, _view(scope), qualname, context, ancestors)
        for child in ast.iter_child_nodes(node):
            self.expression(child, scope, qualname, context, ancestors)

    def bind(self, scope, statement):
        self.builder.taint_attributes(statement, scope)
        result = _view(invalidate_configuration(self.builder, statement, scope))
        if isinstance(statement, (ast.Import, ast.ImportFrom)):
            imported = SourceModule.from_tree(ast.Module(body=[statement], type_ignores=[]))
            for name, binding in imported.imports.items():
                result.imports[name] = binding
                result.symtab.pop(name, None)
                result.agent_values.pop(name, None)
                result.snapshot_local_names.add(name)
        elif isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            result.symtab[statement.name] = statement
            result.imports.pop(statement.name, None)
            result.agent_values[statement.name] = (statement, scope)
            result.snapshot_local_names.add(statement.name)
        elif isinstance(statement, (ast.Assign, ast.AnnAssign)):
            from asm.tool_bindings import bind_tool_factory_assignment
            closure_assignment = bind_tool_factory_assignment(self.builder, statement, scope)
            if closure_assignment is not None and not closure_assignment.reason:
                for name, bound in closure_assignment.bindings.items():
                    result.symtab[name] = bound.function
                    result.agent_values[name] = (bound.function, bound.scope)
                    result.imports.pop(name, None)
                    result.snapshot_local_names.add(name)
                return result
            if closure_assignment is not None and closure_assignment.reason:
                for name in _names(statement):
                    result.agent_binding_failures[name] = {
                        "reason": closure_assignment.reason, "evidence_ids": closure_assignment.evidence_ids}
            targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
            for target in targets:
                if isinstance(target, ast.Name) and statement.value is not None:
                    result.symtab[target.id] = statement.value
                    result.imports.pop(target.id, None)
                    result.agent_values[target.id] = (statement.value, scope)
                    result.snapshot_local_names.add(target.id)
                else:
                    result = _unknown(result, _names(target))
        elif isinstance(statement, (ast.AugAssign, ast.Delete, ast.Global, ast.Nonlocal)):
            names = set(statement.names) if isinstance(statement, (ast.Global, ast.Nonlocal)) else _names(statement)
            result = _unknown(result, names)
        walrus_names = {part.target.id for part in self.builder._body_nodes([statement]) if isinstance(part, ast.NamedExpr)}
        if walrus_names:
            result = _unknown(result, walrus_names)
        return result

    def block(self, body, scope, qualname, context, ancestors, *, descend=True):
        for statement in body:
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for decorator in statement.decorator_list:
                    self.expression(decorator, scope, qualname, context, ancestors)
                if descend:
                    name = (qualname + "." if qualname != "<module>" else "") + statement.name
                    self.on_scope(name)
                    parent = getattr(scope, "agent_class_parent", scope)
                    local = self.function_scope(statement, parent)
                    local = bind_parameters(self.builder, statement, local, name)
                    if statement.decorator_list:
                        local.agent_unknown_decorator = True
                    self.block(statement.body, local, name, context, ancestors + (scope,))
                scope = self.bind(scope, statement)
            elif isinstance(statement, ast.ClassDef):
                if descend:
                    name = (qualname + "." if qualname != "<module>" else "") + statement.name
                    self.on_scope(name)
                    local = _view(scope)
                    local.tree = ast.Module(body=statement.body, type_ignores=[])
                    local.agent_class_parent = scope
                    local.snapshot_initializers = []
                    self.block(statement.body, local, name, context, ancestors + (scope,))
                scope = self.bind(scope, statement)
            elif isinstance(statement, ast.If):
                self.expression(statement.test, scope, qualname, context, ancestors)
                scope = invalidate_configuration(self.builder,
                    ast.copy_location(ast.Expr(value=statement.test), statement), scope)
                truth = known_value(self.builder, statement.test, scope)
                if truth is not UNKNOWN:
                    scope = self.block(statement.body if truth else statement.orelse, _view(scope), qualname,
                                       context + (f"if:{'body' if truth else 'else'}@{statement.lineno}",),
                                       ancestors, descend=descend)
                    if getattr(scope, "agent_terminated", False):
                        return scope
                    continue
                branches = []
                for label, branch in (("body", statement.body), ("else", statement.orelse)):
                    branches.append(self.block(branch, _view(scope), qualname,
                               context + (f"if:{label}@{statement.lineno}",), ancestors, descend=descend))
                scope = merge_configuration_uncertainty(scope, branches)
                scope = self.mask_branch_bindings(scope, statement)
                if any(isinstance(node, (ast.Return, ast.Raise)) for node in self.builder._body_nodes([statement])):
                    context += (f"if:fallthrough@{statement.lineno}",)
            elif isinstance(statement, (ast.For, ast.AsyncFor, ast.While)):
                self.expression(statement.test if isinstance(statement, ast.While) else statement.iter,
                                scope, qualname, context, ancestors)
                local = _view(scope) if isinstance(statement, ast.While) else _unknown(scope, _names(statement.target))
                for label, branch in (("body", statement.body), ("else", statement.orelse)):
                    self.block(branch, _view(local), qualname,
                               context + (f"loop:{label}@{statement.lineno}",), ancestors, descend=descend)
                scope = self.mask_branch_bindings(scope, statement)
            elif isinstance(statement, (ast.With, ast.AsyncWith)):
                local = _view(scope)
                for item in statement.items:
                    self.expression(item.context_expr, local, qualname, context, ancestors)
                    if item.optional_vars:
                        local = _unknown(local, _names(item.optional_vars))
                self.block(statement.body, local, qualname, context + (f"with@{statement.lineno}",), ancestors, descend=descend)
                scope = self.mask_branch_bindings(scope, statement)
            elif isinstance(statement, _TRY_TYPES):
                branches = [("body", statement.body), ("else", statement.orelse), ("finally", statement.finalbody)]
                for handler in statement.handlers:
                    local = _unknown(scope, {handler.name}) if handler.name else _view(scope)
                    self.block(handler.body, local, qualname, context + (f"except@{handler.lineno}",), ancestors, descend=descend)
                for label, branch in branches:
                    self.block(branch, _view(scope), qualname, context + (f"try:{label}@{statement.lineno}",), ancestors, descend=descend)
                scope = self.mask_branch_bindings(scope, statement)
            elif isinstance(statement, ast.Match):
                self.expression(statement.subject, scope, qualname, context, ancestors)
                for number, case in enumerate(statement.cases, 1):
                    local = _unknown(scope, _names(case.pattern))
                    self.expression(case.guard, local, qualname, context, ancestors)
                    self.block(case.body, local, qualname, context + (f"match:{number}@{statement.lineno}",), ancestors, descend=descend)
                scope = self.mask_branch_bindings(scope, statement)
            else:
                self.expression(getattr(statement, "value", None), scope, qualname, context, ancestors)
                scope = self.bind(scope, statement)
                if isinstance(statement, (ast.Return, ast.Raise)):
                    context += (f"after-terminal@{statement.lineno}",)
                    if getattr(scope, "agent_configuration", None) is not None:
                        scope.agent_terminated = True
                        return scope
            scope = _view(scope)
            scope.snapshot_initializers.append(statement)
        return scope

    def mask_branch_bindings(self, scope, statement):
        scope = invalidate_configuration(self.builder, statement, scope)
        names = set()
        for node in self.builder._body_nodes([statement]):
            if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
                names.add(node.id)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                imported = SourceModule.from_tree(ast.Module(body=[node], type_ignores=[]))
                names.update(imported.imports)
        return _unknown(scope, names)


def _identity(builder, ident, relative, line):
    identity = StructuralIdentity(kind="declared", source=f"{relative}:{line} (agent definition; runtime reachability not assessed)")
    nodes = {key: value for key, value in builder.nodes.items() if key == ident or key.startswith(ident + ":")}
    edges = [edge for edge in builder.edges if edge["source"] in nodes and edge["target"] in nodes]
    gates = {edge["source"] for edge in edges if edge["relation"] == "requires_approval"}
    delegated_children = {edge["target"] for edge in edges if edge["relation"] == "delegates_to"}
    for key, node in sorted(nodes.items()):
        attrs = node["attributes"]
        if node["kind"] != "agent" or not (attrs.get("constructor") or attrs.get("role") == "subagent"):
            continue
        tool_ids = sorted({edge["target"] for edge in edges if edge["source"] == key and edge["relation"] == "registers_tool"})
        capabilities = []
        capability_basis = []
        tool_effect_coverage = []
        for tool_id in tool_ids:
            tool = nodes[tool_id]["attributes"]
            effects = builder.tool_effects.get(tool_id)
            gate_edges = [edge for edge in edges if edge["source"] == tool_id and edge["relation"] == "requires_approval"]
            gate_evidence = sorted({ref for edge in gate_edges for ref in edge["evidence_ids"]})
            grouping = {}
            for site in effects.sites if effects is not None else []:
                grouping.setdefault((site["operation"], site["substrate"]), []).append(site)
            if effects is not None:
                tool_effect_coverage.append({"tool": tool["public_name"], "tool_id": tool_id,
                    "owner": key, "complete": effects.complete,
                    "supported_effect_sites": len(effects.sites), "unknowns": sorted(effects.unknowns),
                    "closed_no_external_effects": effects.complete and not effects.sites})
            for (operation, substrate), sites in sorted(grouping.items()):
                reason = "EXACT_PATH_SOURCE_EVIDENCE"
                capabilities.append(Capability(tool_name=tool["public_name"], agent=key,
                    operation=operation, substrate=substrate, gated=tool_id in gates,
                    origin="declared", confidence="high", reason=reason))
                witnesses = sorted({ref for site in sites for ref in site["evidence_ids"]} |
                                   {ref for site in sites for condition in site["conditions"] for ref in condition["evidence_ids"]})
                capability_basis.append({"tool": tool["public_name"], "tool_id": tool_id,
                    "owner": key, "invocation_group": tool_id, "independently_callable": False,
                    "operation": operation, "substrate": substrate,
                    "operation_basis": "source_effect", "substrate_basis": "source_effect",
                    "confidence": "high", "needs_review": False, "reason": reason,
                    "evidence_ids": witnesses, "sites": sites,
                    "conditional": all(site["conditional"] for site in sites),
                    "gate": {"status": "configured" if tool_id in gates else "unknown",
                             "scope": "tool_invocation", "evidence_ids": gate_evidence,
                             "runtime_enforcement": "not_assessed"},
                    "motifs": {"gating": "gated" if tool_id in gates else None,
                               "propagation": None, "reversibility": None}})
            if grouping or effects is not None and (effects.complete or not effects.has_effectful_syntax):
                continue
            reasons = sorted({row["reason"] for row in builder.coverage if row["subject"] == tool_id and
                              row["reason"].startswith("HEURISTIC_")})
            confidence = "low"
            reason = "; ".join(reasons) or "OPERATION_AND_SUBSTRATE_REQUIRE_REVIEW"
            capabilities.append(Capability(tool_name=tool["public_name"], agent=key,
                                           operation=tool["operation"], substrate=tool["substrate"],
                                           gated=tool_id in gates, origin="declared",
                                           confidence=confidence, reason=reason))
            capability_basis.append({"tool": tool["public_name"], "tool_id": tool_id,
                                     "owner": key, "invocation_group": tool_id,
                                     "operation": tool["operation"], "substrate": tool["substrate"],
                                     "operation_basis": "heuristic", "substrate_basis": "heuristic",
                                     "confidence": confidence, "needs_review": True, "reason": reason,
                                     "evidence_ids": nodes[tool_id]["evidence_ids"],
                                     "gate": {"status": "configured" if tool_id in gates else "unknown",
                                              "scope": "tool_invocation", "evidence_ids": gate_evidence,
                                              "runtime_enforcement": "not_assessed"},
                                     "motifs": {"gating": "gated" if tool_id in gates else None,
                                                "propagation": None, "reversibility": None}})
        child = attrs.get("role") == "subagent" or key in delegated_children
        composite = build_composite(
            key, workflow_state=False,
            capabilities=capabilities, response_channel=not child, input_boundary=False,
            metadata={"basis": "source_constructor_definition", "framework": attrs.get("framework"),
                      "constructor": attrs.get("constructor"), "tools": [nodes[t]["attributes"]["public_name"] for t in tool_ids],
                      "tool_references": builder.tool_references.get(key, []), "capability_basis": capability_basis,
                      "tool_effect_coverage": tool_effect_coverage,
                      "core_basis": "import-verified constructor contract",
                      "runtime_reachability": "not_assessed"},
        )
        if key == ident:
            composite.input_boundaries.append(InputBoundary())
            composite.metadata["input_boundary_basis"] = "agent_definition_interface; not a running host"
        identity.add(composite)
    for edge in edges:
        if edge["relation"] == "delegates_to" and edge["source"] in identity.composites and edge["target"] in identity.composites:
            identity.delegate(edge["source"], edge["target"])
    coverage = [row for row in builder.coverage if row["subject"] == ident or row["subject"].startswith(ident + ":")]
    for row in coverage:
        if row["status"] != "unknown" or row["area"] in {"host", "inventory", "outcome", "dependencies"}:
            continue
        owner = max((key for key in identity.composites if row["subject"] == key or row["subject"].startswith(key + ":")), key=len, default=ident)
        evidence = next((builder.evidence[ref] for ref in row["evidence_ids"] if ref in builder.evidence), None)
        where, source_line = (evidence["locator"].rsplit(":", 1) if evidence else (relative, line))
        identity.note(Diagnostic(UNRESOLVED if row["reason"].startswith("UNRESOLVED") else UNMODELED,
                                 owner, row["area"], row["subject"], row["reason"], where, int(source_line)))
    reference_rows = [row for key in nodes for row in builder.tool_references.get(key, [])]
    refs = {ref for row in [*nodes.values(), *edges, *coverage, *reference_rows] for ref in row.get("evidence_ids", [])}
    return identity, coverage, [builder.evidence[ref] for ref in sorted(refs)]


def analyze_agents(path: str | Path, *, root: str | Path | None = None, select: str | None = None,
                   bindings: dict | None = None) -> AgentAnalysis:
    """Catalogue verified agent-constructor definitions in one Python file.

    ``select`` is a lexical qualified name or a returned definition ID. Required
    parameters and their defaults remain unbound. Each conditional call site
    has its own record; the result is not an inventory of deployed instances.
    """
    path = Path(path).resolve(strict=True)
    root = Path(root).resolve(strict=True) if root is not None else Path(default_root(str(path))).resolve()
    if not path.is_file() or not root.is_dir() or not path.is_relative_to(root):
        raise ValueError("agent source must be a file inside the project root")
    if path.stat().st_size > 8 * 1024 * 1024:
        raise ValueError("agent source exceeds the 8 MiB file bound")
    relative = path.relative_to(root).as_posix()
    builder = _DefinitionBuilder(root, {"application": {"id": "definitions", "profile": "source",
                                  "entrypoints": {"source": relative + ":source"}}})
    if bindings is not None and (select is None or "#" in select or select == "<module>"):
        raise ValueError("bindings require --select with a lexical factory or method name")
    builder.analysis_bindings = validate_bindings(bindings) if bindings is not None else {}
    builder.binding_scope = select
    builder.bindings_applied = False
    module = builder._module(relative)
    if module is None:
        raise ValueError("agent source could not be parsed")
    analysis = AgentAnalysis(relative, root)
    ordinals = {}
    scopes = {"<module>"}
    candidates = []
    unsupported = []

    def on_call(call, scope, qualname, context, ancestors):
        qualified = builder._qualified(call.func, scope)
        if qualified in CONSTRUCTORS:
            ordinals[qualname] = ordinals.get(qualname, 0) + 1
            ident = f"{relative}:{qualname}#{ordinals[qualname]}"
            candidates.append((ident, call, scope, qualname, context, ancestors, qualified))
        else:
            basename = call.func.id if isinstance(call.func, ast.Name) else call.func.attr if isinstance(call.func, ast.Attribute) else ""
            reason = None
            if basename in {"create_agent", "create_deep_agent", "create_react_agent"}:
                reason = "CONSTRUCTOR_NOT_IMPORT_VERIFIED"
            elif qualified in STATE_GRAPHS or basename == "define_deep_agent":
                reason = "UNSUPPORTED_AGENT_CONSTRUCTION"
            elif basename in {"invoke", "ainvoke", "bind_tools"}:
                reason = "RUNNABLE_CALL_IS_NOT_AGENT_CONSTRUCTOR"
            if reason:
                unsupported.append((qualname, Diagnostic(UNMODELED, qualname, "constructor", basename,
                                                         reason, relative, call.lineno)))

    scope = SourceModule(module.tree, module.display, module.path, {}, {}, builder.loader)
    scope.agent_values = {}
    scope.snapshot_factory = True
    scope.snapshot_local_names = set()
    scope.snapshot_global_module = None
    scope.snapshot_initializers = []
    scope.snapshot_effect_nodes = None
    _Walker(builder, on_call, scopes.add).block(module.tree.body, scope, "<module>", (), ())
    if len(candidates) > 256:
        raise ValueError("agent source exceeds the 256 construction-site bound")
    selected = [candidate for candidate in candidates if select is None or select in {candidate[0], candidate[3]}]
    for ident, call, scope, qualname, context, ancestors, qualified in selected:
        if builder._qualified(call.func, scope) != qualified:
            unsupported.append((qualname, Diagnostic(UNRESOLVED, qualname, "constructor", qualified,
                                                     "CONSTRUCTOR_BINDING_MAY_BE_MUTATED", relative, call.lineno)))
            continue
        builder.factory_scopes = [*ancestors, scope]
        try:
            builder._agent(call, scope, ident, qualname, CONSTRUCTORS[qualified], qualified, 0)
        finally:
            builder.factory_scopes = []
        if any(isinstance(node, ast.Call) for statement in scope.snapshot_initializers for node in builder._body_nodes([statement])):
            builder._gap(ident, "initialization", "INITIALIZATION_EFFECTS_NOT_MODELED", builder._ev(scope, call))
        if getattr(scope, "agent_unknown_decorator", False):
            builder._gap(ident, "initialization", "DEFINITION_DECORATOR_NOT_EVALUATED", builder._ev(scope, call))
        if getattr(scope, "agent_configuration_invalidated", False):
            builder._gap(ident, "configuration", "SUPPLIED_CONFIGURATION_MAY_BE_MUTATED",
                         scope.agent_configuration_invalidation_evidence)
        identity, coverage, evidence = _identity(builder, ident, relative, call.lineno)
        configuration = {"status": "unbound", "parameters": {}, "runtime_reachability": "not_assessed"}
        if bindings is not None:
            witness = binding_evidence(builder.analysis_bindings, select)
            evidence.append(witness)
            configuration = {"status": "supplied", "parameters": builder.analysis_bindings,
                             "evidence_ids": [witness["id"]], "runtime_reachability": "not_assessed",
                             "scope": "selected_definition_parameters",
                             "parameter_resolution": "invalidated" if getattr(scope, "agent_configuration_invalidated", False) else "literal_inputs",
                             "framework_profiles": "not_expanded"}
        for composite in identity:
            composite.metadata["configuration"] = configuration
        analysis.definitions.append(AgentDefinition(ident, relative, call.lineno, qualname, qualified,
                                                   CONSTRUCTORS[qualified], bool(context), context,
                                                   identity, evidence, coverage, configuration=configuration))
    from asm.native import discover_native_agents
    native, native_diagnostics, handled = discover_native_agents(builder, module, relative, select=select)
    for definition in native:
        definition.configuration = {"status": "unbound", "parameters": {}, "runtime_reachability": "not_assessed"}
        if bindings is not None and builder.bindings_applied:
            witness = binding_evidence(builder.analysis_bindings, select)
            definition.evidence.append(witness)
            definition.configuration = {"status": "supplied", "parameters": builder.analysis_bindings,
                "evidence_ids": [witness["id"]], "scope": "selected_definition_parameters",
                "runtime_reachability": "not_assessed", "framework_profiles": "not_expanded"}
        for composite in definition.identity:
            composite.metadata["configuration"] = definition.configuration
    analysis.definitions.extend(native)
    if len(analysis.definitions) > 256:
        raise ValueError("agent source exceeds the 256 definition bound")
    if select is not None and select not in scopes and select not in {candidate[0] for candidate in candidates} | {d.id for d in native}:
        raise ValueError(f"selected agent definition or lexical scope was not found: {select}")
    analysis.diagnostics = [diagnostic for name, diagnostic in unsupported if
                            (select is None or select == name) and not (
                                diagnostic.line in handled and diagnostic.reason == "UNSUPPORTED_AGENT_CONSTRUCTION")]
    analysis.diagnostics.extend(diagnostic for diagnostic in native_diagnostics
                                if select is None or select == diagnostic.composite)
    if not analysis.definitions:
        analysis.diagnostics.append(Diagnostic(UNRESOLVED, select or "<module>", "constructor", select or relative,
                                               "NO_IMPORT_VERIFIED_AGENT_DEFINITIONS", relative, 1))
    return analysis
