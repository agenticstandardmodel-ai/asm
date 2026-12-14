"""Bounded source resolution for tools returned by local Python factories.

The result establishes a callable definition and its captured binding context,
not that a factory ran, that a tool was exposed by a model, or that its effects
occurred. No target module, factory, decorator, or configuration is evaluated.
"""

from __future__ import annotations

import ast
import copy
from dataclasses import dataclass, field

from asm.extraction.references import MAX_DEPTH, SourceModule
from asm.snapshot.source import TOOL_DECORATORS


@dataclass
class BoundTool:
    function: ast.FunctionDef | ast.AsyncFunctionDef
    scope: SourceModule
    metadata: dict

    @property
    def evidence_ids(self) -> list[str]:
        return self.metadata["evidence_ids"]


@dataclass
class ToolFactoryResolution:
    tools: tuple[BoundTool, ...] = ()
    sequence: bool = False
    reason: str | None = None
    evidence_ids: list[str] = field(default_factory=list)

    @property
    def single(self) -> BoundTool | None:
        return self.tools[0] if not self.reason and not self.sequence and len(self.tools) == 1 else None


@dataclass
class ToolFactoryAssignment:
    bindings: dict[str, BoundTool] = field(default_factory=dict)
    reason: str | None = None
    evidence_ids: list[str] = field(default_factory=list)


def _view(scope):
    result = copy.copy(scope)
    result.symtab = dict(scope.symtab)
    result.imports = dict(scope.imports)
    result.agent_values = dict(getattr(scope, "agent_values", {}))
    result.snapshot_local_names = set(getattr(scope, "snapshot_local_names", set()))
    result.snapshot_initializers = list(getattr(scope, "snapshot_initializers", []))
    result.snapshot_effect_nodes = None
    return result


def _store(scope, name, value, origin):
    result = _view(scope)
    result.symtab[name] = value
    result.imports.pop(name, None)
    result.agent_values[name] = (value, origin)
    result.snapshot_local_names.add(name)
    return result


def _arguments(function, call, caller, definition):
    """Bind syntax to parameters; do not substitute values by executing it."""
    args = function.args
    positional = [*args.posonlyargs, *args.args]
    if (args.vararg or args.kwarg or len(call.args) > len(positional) or
            any(isinstance(value, ast.Starred) for value in call.args) or
            any(keyword.arg is None for keyword in call.keywords)):
        return None
    bound = {arg.arg: (value, caller) for arg, value in zip(positional, call.args)}
    allowed_keywords = {arg.arg for arg in [*args.args, *args.kwonlyargs]}
    for keyword in call.keywords:
        if keyword.arg not in allowed_keywords or keyword.arg in bound:
            return None
        bound[keyword.arg] = (keyword.value, caller)
    defaults = dict(zip([arg.arg for arg in positional[len(positional) - len(args.defaults):]],
                        args.defaults))
    defaults.update({arg.arg: value for arg, value in zip(args.kwonlyargs, args.kw_defaults)
                     if value is not None})
    for arg in [*positional, *args.kwonlyargs]:
        if arg.arg not in bound:
            if arg.arg not in defaults:
                return None
            bound[arg.arg] = (defaults[arg.arg], definition)
    return bound


def _free_names(builder, function):
    parameters = [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]
    parameters += [arg for arg in (function.args.vararg, function.args.kwarg) if arg is not None]
    local = {arg.arg for arg in parameters}
    loaded = set()
    for node in builder._body_nodes(function.body):
        if isinstance(node, ast.Name):
            (loaded if isinstance(node.ctx, ast.Load) else local).add(node.id)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            local.add(node.name)
        elif isinstance(node, ast.Import):
            local.update(alias.asname or alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            local.update(alias.asname or alias.name for alias in node.names)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            local.add(node.name)
    free = loaded - local
    # Decorators and defaults are evaluated in the factory's scope when the
    # nested definition is formed. A later assignment cannot be substituted
    # for that earlier public name or default argument.
    for expression in [*function.decorator_list, *function.args.defaults,
                       *(value for value in function.args.kw_defaults if value is not None)]:
        free.update(node.id for node in ast.walk(expression)
                    if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load))
    return free


def _capture_rows(builder, function, scope, factory_locals, seen=None):
    seen = set() if seen is None else seen
    rows, unknowns = [], set()
    for name in sorted(_free_names(builder, function) & factory_locals):
        if name in seen:
            continue
        seen.add(name)
        expression, origin = builder._resolve(ast.Name(id=name), scope)
        evidence = builder._ev(origin, expression) if hasattr(expression, "lineno") else []
        assigned = scope.agent_values.get(name)
        if assigned is not None and hasattr(assigned[0], "lineno"):
            evidence = sorted(set(evidence + builder._ev(assigned[1], assigned[0])))
        if expression is None and builder._qualified(ast.Name(id=name), scope):
            status = "imported_symbol"
        elif isinstance(expression, (ast.FunctionDef, ast.AsyncFunctionDef)):
            status = "source_callable"
            nested, gaps = _capture_rows(builder, expression, scope, factory_locals, seen)
            rows.extend(nested)
            unknowns.update(gaps)
        else:
            try:
                ast.literal_eval(expression)
                status = "literal"
            except (TypeError, ValueError, SyntaxError, RecursionError):
                status = "source_expression" if expression is not None else "unresolved"
                # These values can select targets and behavior; their presence
                # must never be confused with a resolved deployment profile.
                unknowns.add("UNRESOLVED_CLOSURE_CONFIGURATION")
        rows.append({"name": name, "status": status, "evidence_ids": evidence})
    return sorted(rows, key=lambda row: row["name"]), unknowns


def _contains_local_callable(builder, expression, scope, definitions, seen=None, depth=0):
    """A callable or a container containing one may escape through an alias."""
    if depth > MAX_DEPTH:
        return True
    seen = set() if seen is None else seen
    node, origin = builder._resolve(expression, scope, depth + 1)
    key = (id(node), id(origin))
    if key in seen:
        return False
    seen.add(key)
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return node in definitions.values()
    values = node.elts if isinstance(node, (ast.Tuple, ast.List, ast.Set)) else (
        [*node.keys, *node.values] if isinstance(node, ast.Dict) else []
    )
    return any(_contains_local_callable(builder, value, origin, definitions, seen, depth + 1)
               for value in values if value is not None)


def resolve_tool_factory(builder, call, scope, *, depth=0):
    """Resolve one inspectable local factory's callable or literal tuple/list.

    Return ``None`` when ``call`` is not a local function call. A recognized
    but unsupported factory returns a result with ``reason`` and no tools.
    ``single`` is populated only for a callable result, never for a tuple.
    Each returned scope carries ``agent_tool_binding`` provenance for the
    caller to attach to the owning tool registration.
    """
    if not isinstance(call, ast.Call):
        return None
    if depth > MAX_DEPTH:
        return ToolFactoryResolution(reason="TOOL_FACTORY_DEPTH_LIMIT")
    active = getattr(builder, "_active_tool_factories", set())
    key = (id(call), id(scope))
    if key in active:
        return ToolFactoryResolution(reason="RECURSIVE_TOOL_FACTORY")
    builder._active_tool_factories = active
    active.add(key)
    try:
        return _resolve_factory(builder, call, scope, depth)
    finally:
        active.remove(key)


def _resolve_factory(builder, call, caller, depth):
    factory, origin = builder._resolve(call.func, caller, depth + 1)
    if not isinstance(factory, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return None
    evidence = sorted(set(builder._ev(caller, call) + builder._ev(origin, factory)))

    def failed(reason):
        return ToolFactoryResolution(reason=reason, evidence_ids=evidence)

    if isinstance(factory, ast.AsyncFunctionDef):
        return failed("ASYNC_TOOL_FACTORY_REQUIRES_AWAIT")
    if factory.decorator_list:
        return failed("UNRESOLVED_TOOL_FACTORY_DECORATOR")
    returns = [node for node in builder._body_nodes(factory.body) if isinstance(node, ast.Return)]
    if len(returns) != 1 or not factory.body or factory.body[-1] is not returns[0]:
        return failed("TOOL_FACTORY_RETURN_NOT_UNCONDITIONAL")
    result_statement = returns[0]
    evidence = sorted(set(evidence + builder._ev(origin, result_statement)))
    scope = builder._function_scope(factory, origin)
    scope = _view(scope)
    scope.agent_values = {}
    scope.snapshot_factory = True
    scope.snapshot_initializers = []
    local_names = set(scope.snapshot_local_names)
    for name in local_names:
        scope.symtab[name] = ast.Name(id="<unresolved-factory-local>")
        scope.imports.pop(name, None)
    bound = _arguments(factory, call, caller, scope.snapshot_global_module)
    if bound is None:
        return failed("UNRESOLVED_TOOL_FACTORY_ARGUMENTS")
    for name, (value, value_origin) in bound.items():
        scope = _store(scope, name, value, value_origin)
    definitions = {}
    writes = {name: [factory.lineno] for name in bound}
    unknowns = set()
    if builder._opaque_module_effects(origin):
        unknowns.add("TOOL_FACTORY_MODULE_INITIALIZATION_NOT_EVALUATED")
    for statement in factory.body[:-1]:
        if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
            definitions[statement.name] = statement
            scope = _view(scope)
            scope.symtab[statement.name] = statement
            scope.imports.pop(statement.name, None)
            scope.agent_values.pop(statement.name, None)
            scope.snapshot_local_names.add(statement.name)
            writes.setdefault(statement.name, []).append(statement.lineno)
        elif isinstance(statement, (ast.Assign, ast.AnnAssign)):
            targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target]
            if statement.value is None or not all(isinstance(target, ast.Name) for target in targets):
                return failed("UNRESOLVED_TOOL_FACTORY_MUTATION")
            if any(isinstance(node, (ast.NamedExpr, ast.Await, ast.Yield, ast.YieldFrom))
                   for node in ast.walk(statement.value)):
                return failed("UNRESOLVED_TOOL_FACTORY_INITIALIZER")
            # A returned callable handed to arbitrary initialization can be
            # replaced or altered even when the statement merely assigns its
            # result. Do not mistake that for a simple alias declaration.
            for node in ast.walk(statement.value):
                if not isinstance(node, ast.Call):
                    continue
                exposed = [*node.args, *(keyword.value for keyword in node.keywords)]
                if isinstance(node.func, ast.Attribute):
                    exposed.append(node.func.value)
                if any(_contains_local_callable(builder, argument, scope, definitions)
                       for argument in exposed):
                    return failed("TOOL_FACTORY_CALLABLE_ESCAPES")
            previous = scope
            for target in targets:
                scope = _store(scope, target.id, statement.value, previous)
                writes.setdefault(target.id, []).append(statement.lineno)
            if any(isinstance(node, ast.Call) for node in ast.walk(statement.value)):
                unknowns.add("TOOL_FACTORY_INITIALIZATION_NOT_EVALUATED")
        elif isinstance(statement, (ast.Import, ast.ImportFrom)):
            imported = SourceModule.from_tree(ast.Module(body=[statement], type_ignores=[]))
            scope = _view(scope)
            for name, binding in imported.imports.items():
                scope.imports[name] = binding
                scope.symtab.pop(name, None)
                scope.agent_values.pop(name, None)
                scope.snapshot_local_names.add(name)
                writes.setdefault(name, []).append(statement.lineno)
        elif isinstance(statement, ast.Pass) or (
            isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Constant)
            and isinstance(statement.value.value, str)
        ):
            pass
        else:
            return failed("UNSUPPORTED_TOOL_FACTORY_CONTROL_FLOW_OR_EFFECTS")
        scope.snapshot_initializers.append(statement)
    value, value_origin = builder._resolve(result_statement.value, scope, depth + 1)
    sequence = isinstance(value, (ast.Tuple, ast.List))
    values = [(item, value_origin) for item in value.elts] if sequence else [(result_statement.value, scope)]
    if not values or len(values) > 64:
        return failed("UNSUPPORTED_TOOL_FACTORY_RESULT_SHAPE")
    tools = []
    for value, value_origin in values:
        function, _ = builder._resolve(value, value_origin, depth + 1)
        if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)) or function not in definitions.values():
            return failed("TOOL_FACTORY_RETURN_NOT_LOCAL_CALLABLE")
        if any(isinstance(node, ast.Nonlocal) for node in ast.walk(factory)):
            return failed("UNRESOLVED_MUTABLE_CLOSURE")
        captures, capture_unknowns = _capture_rows(builder, function, scope, local_names)
        capture_names = {row["name"] for row in captures}
        if any(name in capture_names | {function.name} and any(line > function.lineno for line in lines)
               for name, lines in writes.items()):
            return failed("UNRESOLVED_MUTABLE_CLOSURE")
        for decorator in function.decorator_list:
            target = decorator.func if isinstance(decorator, ast.Call) else decorator
            if builder._qualified(target, scope) not in TOOL_DECORATORS:
                return failed("UNRESOLVED_TOOL_FACTORY_RESULT_DECORATOR")
        closing = _view(scope)
        metadata = {
            "basis": "source_returned_closure",
            "factory": factory.name,
            "function": function.name,
            "evidence_ids": sorted(set(evidence + builder._ev(origin, function) +
                                       [ref for row in captures for ref in row["evidence_ids"]])),
            "captures": captures,
            "unknowns": sorted(unknowns | capture_unknowns),
            "runtime_reachability": "not_assessed",
        }
        closing.agent_tool_binding = metadata
        tools.append(BoundTool(function, closing, metadata))
    return ToolFactoryResolution(tuple(tools), sequence, evidence_ids=evidence)


def bind_tool_factory_assignment(builder, statement, scope):
    """Resolve exact, flat tuple/list unpacking without running the factory.

    A caller should retain the existing unknown-binding behavior when this
    returns ``None`` or a nonempty ``reason``. Successful entries can be stored
    as ``scope.agent_values[name] = (bound.function, bound.scope)``.
    """
    if not isinstance(statement, ast.Assign) or len(statement.targets) != 1:
        return None
    target = statement.targets[0]
    if not isinstance(target, (ast.Tuple, ast.List)):
        return None
    call, origin = builder._resolve(statement.value, scope)
    if not isinstance(call, ast.Call):
        return None
    result = resolve_tool_factory(builder, call, origin)
    if result is None:
        return None
    evidence = sorted(set(result.evidence_ids + builder._ev(scope, statement)))
    if result.reason:
        return ToolFactoryAssignment(reason=result.reason, evidence_ids=evidence)
    if (not result.sequence or len(target.elts) != len(result.tools) or
            not all(isinstance(item, ast.Name) for item in target.elts) or
            len({item.id for item in target.elts}) != len(target.elts)):
        return ToolFactoryAssignment(reason="UNRESOLVED_TOOL_FACTORY_UNPACKING", evidence_ids=evidence)
    bindings = {}
    for name, tool in zip(target.elts, result.tools):
        closing = _view(tool.scope)
        metadata = {**tool.metadata, "evidence_ids": sorted(set(tool.evidence_ids + evidence))}
        closing.agent_tool_binding = metadata
        bindings[name.id] = BoundTool(tool.function, closing, metadata)
    return ToolFactoryAssignment(bindings, evidence_ids=evidence)
