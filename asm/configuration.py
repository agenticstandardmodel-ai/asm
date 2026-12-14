"""Literal configuration selection, never Python evaluation or host lookup."""

from __future__ import annotations

import ast
import hashlib
import json
import math


UNKNOWN = object()


def validate_bindings(bindings):
    if not isinstance(bindings, dict) or any(not isinstance(key, str) or not key.isidentifier() for key in bindings):
        raise ValueError("bindings must be an object mapping parameter names to JSON values")

    def valid(value, depth=0):
        if depth > 32:
            return False
        if value is None or type(value) in {bool, int, str}:
            return True
        if type(value) is float:
            return math.isfinite(value)
        if type(value) is list:
            return all(valid(item, depth + 1) for item in value)
        if type(value) is dict:
            return all(type(key) is str and valid(item, depth + 1) for key, item in value.items())
        return False

    if not valid(bindings) or len(json.dumps(bindings)) > 65536:
        raise ValueError("bindings must contain bounded, finite JSON values")
    return json.loads(json.dumps(bindings))


def binding_evidence(bindings, select):
    content = json.dumps({"select": select, "parameters": bindings}, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(content.encode()).hexdigest()
    return {"id": "config-" + digest[:20], "type": "configuration",
            "locator": "analysis-bindings", "sha256": digest, "parameters": bindings,
            "selection": select, "basis": "supplied_analysis_configuration"}


def known_value(builder, node, scope, depth=0):
    """Return a JSON-like literal, or UNKNOWN; no callables are invoked."""
    if node is None or depth > 32:
        return UNKNOWN
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.Name, ast.Attribute)):
        value, origin = builder._resolve(node, scope)
        if value is None or value is node:
            return UNKNOWN
        return known_value(builder, value, origin, depth + 1)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        values = [known_value(builder, item, scope, depth + 1) for item in node.elts]
        if any(item is UNKNOWN for item in values):
            return UNKNOWN
        if isinstance(node, ast.Set):
            try:
                return set(values)
            except TypeError:
                return UNKNOWN
        return values if isinstance(node, ast.List) else tuple(values)
    if isinstance(node, ast.Dict):
        result = {}
        for key, value in zip(node.keys, node.values):
            key, value = known_value(builder, key, scope, depth + 1), known_value(builder, value, scope, depth + 1)
            if key is UNKNOWN or value is UNKNOWN:
                return UNKNOWN
            try:
                result[key] = value
            except TypeError:
                return UNKNOWN
        return result
    if isinstance(node, ast.Subscript):
        value = known_value(builder, node.value, scope, depth + 1)
        key = known_value(builder, node.slice, scope, depth + 1)
        if type(value) not in {dict, list, tuple, str} or key is UNKNOWN:
            return UNKNOWN
        try:
            return value[key]
        except (KeyError, IndexError, TypeError):
            return UNKNOWN
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get":
        value = known_value(builder, node.func.value, scope, depth + 1)
        args = [known_value(builder, arg, scope, depth + 1) for arg in node.args]
        if type(value) is dict and 1 <= len(args) <= 2 and not node.keywords and all(arg is not UNKNOWN for arg in args):
            try:
                return value.get(*args)
            except TypeError:
                pass
        return UNKNOWN
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        value = known_value(builder, node.operand, scope, depth + 1)
        return UNKNOWN if value is UNKNOWN else not value
    if isinstance(node, ast.BoolOp):
        for item in node.values:
            value = known_value(builder, item, scope, depth + 1)
            if value is UNKNOWN:
                return UNKNOWN
            if bool(value) != isinstance(node.op, ast.And):
                return value
        return value
    if isinstance(node, ast.Compare):
        left = known_value(builder, node.left, scope, depth + 1)
        if left is UNKNOWN:
            return UNKNOWN
        for operation, comparator in zip(node.ops, node.comparators):
            right = known_value(builder, comparator, scope, depth + 1)
            if right is UNKNOWN:
                return UNKNOWN
            try:
                if isinstance(operation, ast.Eq): outcome = left == right
                elif isinstance(operation, ast.NotEq): outcome = left != right
                elif isinstance(operation, ast.Is) and (left is None or right is None): outcome = left is right
                elif isinstance(operation, ast.IsNot) and (left is None or right is None): outcome = left is not right
                elif isinstance(operation, ast.In): outcome = left in right
                elif isinstance(operation, ast.NotIn): outcome = left not in right
                elif isinstance(operation, ast.Lt): outcome = left < right
                elif isinstance(operation, ast.LtE): outcome = left <= right
                elif isinstance(operation, ast.Gt): outcome = left > right
                elif isinstance(operation, ast.GtE): outcome = left >= right
                else: return UNKNOWN
            except TypeError:
                return UNKNOWN
            if not outcome:
                return False
            left = right
        return True
    if isinstance(node, ast.IfExp):
        test = known_value(builder, node.test, scope, depth + 1)
        return UNKNOWN if test is UNKNOWN else known_value(builder, node.body if test else node.orelse, scope, depth + 1)
    return UNKNOWN


def bind_parameters(builder, function, scope, qualname):
    if not getattr(builder, "analysis_bindings", None) or getattr(builder, "binding_scope", None) != qualname:
        return scope
    parameters = {arg.arg for arg in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]}
    missing = set(builder.analysis_bindings) - parameters
    if missing:
        raise ValueError("bindings name unknown parameters in " + qualname + ": " + ", ".join(sorted(missing)))
    from asm.agents import _view
    scope = _view(scope)
    for name, value in builder.analysis_bindings.items():
        literal = ast.parse(repr(value), mode="eval").body
        scope.symtab[name] = literal
        scope.agent_values.pop(name, None)
        scope.imports.pop(name, None)
    scope.agent_configuration = builder.analysis_bindings
    scope.agent_configuration_nodes = {name: scope.symtab[name] for name in builder.analysis_bindings}
    builder.bindings_applied = True
    return scope


def invalidate_configuration(builder, statement, scope):
    """Discard supplied mutable values after visible mutation or escape."""
    tracked = getattr(scope, "agent_configuration_nodes", {})
    if not tracked:
        return scope
    mutable = {id(node) for node in tracked.values() if isinstance(node, (ast.Dict, ast.List))}
    touched = set()

    def root_value(node):
        origin = scope
        for _ in range(32):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get":
                node = node.func.value
            while isinstance(node, (ast.Subscript, ast.Attribute)):
                node = node.value
            value, origin = builder._resolve(node, origin)
            if value is node or not isinstance(value, (ast.Name, ast.Subscript, ast.Attribute, ast.Call)):
                return id(value)
            if isinstance(value, ast.Call) and not (isinstance(value.func, ast.Attribute) and value.func.attr == "get"):
                return id(value)
            node = value
        return None

    nodes = list(builder._body_nodes([statement]))
    if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef)):
        headers = [*statement.decorator_list, *statement.args.defaults,
                   *(value for value in statement.args.kw_defaults if value is not None)]
        headers += [argument.annotation for argument in [*statement.args.posonlyargs, *statement.args.args,
                    *statement.args.kwonlyargs] if argument.annotation is not None]
        if statement.returns is not None:
            headers.append(statement.returns)
        nodes.extend(node for header in headers for node in ast.walk(header))
    elif isinstance(statement, ast.ClassDef):
        nodes.extend(node for header in [*statement.decorator_list, *statement.bases,
                     *(keyword.value for keyword in statement.keywords)] for node in ast.walk(header))
    for node in nodes:
        if isinstance(node, (ast.Subscript, ast.Attribute)) and isinstance(node.ctx, (ast.Store, ast.Del)):
            touched.add(root_value(node.value))
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute):
                if node.func.attr not in {"get", "keys", "values", "items", "copy"}:
                    touched.add(root_value(node.func.value))
            for argument in [*node.args, *(keyword.value for keyword in node.keywords)]:
                touched.update(root_value(nested) for nested in ast.walk(argument))
    touched &= mutable
    if not touched:
        return scope
    from asm.agents import _unknown
    names = {name for name in set(scope.symtab) | set(getattr(scope, "agent_values", {}))
             if root_value(ast.Name(id=name)) in touched}
    result = _unknown(scope, names)
    result.agent_configuration_invalidated = True
    result.agent_configuration_invalidation_evidence = builder._ev(scope, statement)
    return result


def merge_configuration_uncertainty(scope, branches):
    """A possible branch mutation invalidates the pre-branch scenario value."""
    invalid = [branch for branch in branches if getattr(branch, "agent_configuration_invalidated", False)]
    if not invalid:
        return scope
    from asm.agents import _unknown
    # Every visible alias may contain a reference to mutable configuration.
    # Clearing just the parameter would allow an old captured alias to escape.
    names = set(getattr(scope, "agent_values", {})) | set(getattr(scope, "agent_configuration_nodes", {}))
    result = _unknown(scope, names)
    result.agent_configuration_invalidated = True
    result.agent_configuration_invalidation_evidence = invalid[0].agent_configuration_invalidation_evidence
    return result
