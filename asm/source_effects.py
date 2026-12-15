"""Bounded operation witnesses for one source-resolved callable.

Effects belong to a tool invocation. A witness is a source-level possibility,
not evidence that a call ran, succeeded, or passed an enforced approval gate.
The recognizer deliberately excludes arbitrary callees, generators and loop
execution. Unknown effects do not erase supported effects in the same body.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field


_PATH_EFFECTS = {
    "read_text": "R_t", "read_bytes": "R_t",
    "write_text": "W_t", "write_bytes": "W_t", "unlink": "W_t",
}
_PATH_HELPERS = {"exists", "resolve", "absolute", "expanduser", "with_name", "with_suffix", "joinpath"}


@dataclass
class ToolEffects:
    sites: list[dict] = field(default_factory=list)
    unknowns: set[str] = field(default_factory=set)
    has_effectful_syntax: bool = False

    @property
    def complete(self):
        return not self.unknowns


def collect_tool_effects(builder, function, module) -> ToolEffects:
    """Read supported callable syntax without importing or evaluating it."""
    # This helper is called after the agents module has initialized.
    from asm.agents import _Walker, _view
    from asm.configuration import UNKNOWN, known_value

    result = ToolEffects()
    if any(isinstance(node, (ast.Yield, ast.YieldFrom)) for node in builder._body_nodes(function.body)):
        result.unknowns.add("DEFERRED_GENERATOR_EFFECTS_NOT_MODELED")
        result.has_effectful_syntax = True
        return result
    walker = _Walker(builder, lambda *_: None, lambda *_: None)
    scope = walker.function_scope(function, module)
    escaped = set()
    tainted_names = set()

    def condition(test, origin, outcome, kind="branch"):
        return {"kind": kind, "expression": ast.unparse(test), "outcome": outcome,
                "evidence_ids": builder._ev(origin, test)}

    def literal_truth(test, origin):
        value = known_value(builder, test, origin)
        return None if value is UNKNOWN else bool(value)

    def path_value(node, origin):
        if any(isinstance(part, ast.Name) and part.id in tainted_names for part in ast.walk(node)):
            return None
        value, defining = builder._resolve(node, origin)
        if value is None or not builder._pathlike(value, defining):
            return None
        return value, defining

    def passed_paths(node, origin, depth=0):
        """Find Path values actually passed, not receivers of returned data."""
        if depth > 32:
            return
        path = path_value(node, origin)
        if path is not None:
            yield path
            return
        if isinstance(node, (ast.Name, ast.Attribute)):
            value, defining = builder._resolve(node, origin)
            if value is not None and value is not node:
                yield from passed_paths(value, defining, depth + 1)
        elif isinstance(node, (ast.List, ast.Tuple, ast.Set)):
            for value in node.elts:
                yield from passed_paths(value, origin, depth + 1)
        elif isinstance(node, ast.Dict):
            for value in [*node.keys, *node.values]:
                if value is not None:
                    yield from passed_paths(value, origin, depth + 1)
        elif isinstance(node, (ast.Starred, ast.IfExp, ast.BoolOp, ast.BinOp)):
            for child in ast.iter_child_nodes(node):
                yield from passed_paths(child, origin, depth + 1)
        # Unknown calls already inspect their own arguments. A known Path
        # read returns contents; passing those contents does not pass Path.

    def scan_expression(node, origin, conditions):
        if node is None:
            return
        if isinstance(node, (ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
            result.unknowns.add("DEFERRED_OR_COMPREHENSION_EFFECTS_NOT_MODELED")
            return
        if isinstance(node, ast.NamedExpr):
            result.unknowns.add("ASSIGNMENT_EXPRESSION_EFFECTS_NOT_MODELED")
            tainted_names.add(node.target.id)
            scan_expression(node.value, origin, conditions)
            return
        if isinstance(node, ast.IfExp):
            scan_expression(node.test, origin, conditions)
            truth = literal_truth(node.test, origin)
            for outcome, branch in ((True, node.body), (False, node.orelse)):
                if truth is None or truth == outcome:
                    scan_expression(branch, origin, conditions + [condition(node.test, origin, outcome)])
            return
        if isinstance(node, ast.BoolOp):
            previous = list(conditions)
            for value in node.values:
                scan_expression(value, origin, previous)
                previous = previous + [condition(value, origin, isinstance(node.op, ast.And), "short_circuit")]
                truth = literal_truth(value, origin)
                if truth is not None and truth != isinstance(node.op, ast.And):
                    break
            return
        if isinstance(node, ast.Compare):
            scan_expression(node.left, origin, conditions)
            left = node.left
            active = list(conditions)
            for operation, right in zip(node.ops, node.comparators):
                scan_expression(right, origin, active)
                comparison = ast.copy_location(ast.Compare(left=left, ops=[operation], comparators=[right]), node)
                truth = literal_truth(comparison, origin)
                if truth is False:
                    break
                if truth is None:
                    result.unknowns.add("UNRESOLVED_EXPRESSION_EFFECTS")
                    active.append(condition(comparison, origin, True, "short_circuit"))
                left = right
            return
        if isinstance(node, ast.Call):
            result.has_effectful_syntax = True
            # Python evaluates argument expressions before invoking the callee.
            for argument in [*node.args, *(keyword.value for keyword in node.keywords)]:
                scan_expression(argument, origin, conditions)
            if isinstance(node.func, ast.Attribute):
                scan_expression(node.func.value, origin, conditions)
                path = path_value(node.func.value, origin)
                if path is not None:
                    value, defining = path
                    token = (id(value), defining.path)
                    method = node.func.attr
                    if method in _PATH_EFFECTS and token not in escaped:
                        witnesses = sorted(set(builder._ev(origin, node) + builder._ev(defining, value)))
                        result.sites.append({"operation": _PATH_EFFECTS[method], "substrate": "F_s",
                                             "method": method, "evidence_ids": witnesses,
                                             "conditions": list(conditions), "conditional": bool(conditions),
                                             "reachability": "may_execute", "basis": "exact_path_receiver"})
                        return
                    if method in _PATH_HELPERS and token not in escaped:
                        # Existence/type construction supports the path or its
                        # guard, not an additional independently callable tool.
                        result.unknowns.add("PATH_HELPER_EFFECTS_NOT_PROJECTED")
                        return
                    result.unknowns.add("UNRESOLVED_PATH_OPERATION_OR_MUTATION")
            if builder._qualified(node.func, origin) in {"pathlib.Path", "pathlib.PosixPath", "pathlib.WindowsPath"}:
                return
            for argument in [*node.args, *(keyword.value for keyword in node.keywords)]:
                for path in passed_paths(argument, origin):
                    escaped.add((id(path[0]), path[1].path))
            result.unknowns.add("UNRESOLVED_CALL_EFFECTS")
            return
        if isinstance(node, (ast.Subscript, ast.Attribute, ast.BinOp, ast.UnaryOp, ast.Compare,
                             ast.JoinedStr, ast.FormattedValue, ast.NamedExpr)):
            # Python dispatch and formatting can run user code. We may still
            # retain explicit inner Path witnesses, but never prove absence.
            result.unknowns.add("UNRESOLVED_EXPRESSION_EFFECTS")
        for child in ast.iter_child_nodes(node):
            scan_expression(child, origin, conditions)

    def block(body, origin, conditions):
        active = list(conditions)
        for statement in body:
            if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                result.unknowns.add("NESTED_DEFINITION_EFFECTS_NOT_MODELED")
                origin = walker.bind(origin, statement)
                continue
            if isinstance(statement, ast.If):
                scan_expression(statement.test, origin, active)
                truth = literal_truth(statement.test, origin)
                if truth is not None:
                    origin, terminated = block(statement.body if truth else statement.orelse, origin, active)
                    if terminated:
                        return origin, True
                    continue
                _, then_ends = block(statement.body, _view(origin), active + [condition(statement.test, origin, True)])
                _, else_ends = block(statement.orelse, _view(origin), active + [condition(statement.test, origin, False)])
                if then_ends and else_ends:
                    return origin, True
                if then_ends != else_ends:
                    active.append(condition(statement.test, origin, not then_ends, "fallthrough"))
                origin = walker.mask_branch_bindings(origin, statement)
                continue
            if isinstance(statement, (ast.Return, ast.Raise)):
                scan_expression(getattr(statement, "value", None) or getattr(statement, "exc", None), origin, active)
                return origin, True
            if isinstance(statement, (ast.Expr, ast.Assign, ast.AnnAssign)):
                scan_expression(statement.value, origin, active)
                targets = statement.targets if isinstance(statement, ast.Assign) else [statement.target] if isinstance(statement, ast.AnnAssign) else []
                if any(not isinstance(target, ast.Name) for target in targets):
                    result.has_effectful_syntax = True
                    result.unknowns.add("UNRESOLVED_ASSIGNMENT_EFFECTS")
                origin = walker.bind(origin, statement)
                continue
            if isinstance(statement, ast.Pass):
                continue
            # A loop, exception handler, context manager, import, mutation or
            # dynamic scope is not transparent merely because a Path call is
            # lexically inside it.
            result.unknowns.add("UNSUPPORTED_EFFECT_CONTROL_FLOW")
            result.has_effectful_syntax = True
            # Unsupported control may terminate, defer, rebind or skip the
            # remainder. Preserve earlier witnesses; do not invent later ones.
            return origin, True
        return origin, False

    block(function.body, scope, [])
    return result
