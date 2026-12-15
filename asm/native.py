"""Bounded source recognition of native model/tool feedback agents.

``StateGraph`` is a workflow builder, not an agent declaration. This module
requires a verified model with tool binding, a message-state round trip and
a model/tool feedback path. Its results describe source definitions only.
Neither the target Python nor a model is imported or executed.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from asm.coverage import Diagnostic, UNMODELED, UNRESOLVED, expr_text
from asm.extraction.ast_utils import call_kwargs
from asm.extraction.references import MAX_DEPTH, SourceModule
from asm.snapshot.source import STATE_GRAPHS, TOOL_NODES

if TYPE_CHECKING:
    from asm.agents import AgentDefinition


# Exact imported contracts, deliberately not a suffix/"LLM" name heuristic.
_CHAT_MODELS = {
    "langchain.chat_models.init_chat_model",
    "langchain.chat_models.base.init_chat_model",
    "langchain_openai.ChatOpenAI",
    "langchain_openai.chat_models.ChatOpenAI",
    "langchain_openai.chat_models.base.ChatOpenAI",
    "langchain_openai.AzureChatOpenAI",
    "langchain_anthropic.ChatAnthropic",
    "langchain_anthropic.chat_models.ChatAnthropic",
    "langchain_aws.ChatBedrockConverse",
    "langchain_aws.chat_models.bedrock_converse.ChatBedrockConverse",
}
_MODEL_WRAPPERS = {"with_config", "with_retry", "with_fallbacks"}
_COMMANDS = {"langgraph.types.Command"}
_TOOL_MESSAGES = {"langchain_core.messages.ToolMessage", "langchain_core.messages.tool.ToolMessage"}


@dataclass
class _Site:
    node: ast.AST
    scope: SourceModule
    qualname: str
    context: tuple[str, ...]
    ancestors: tuple[SourceModule, ...] = ()


@dataclass
class _Function:
    node: ast.FunctionDef | ast.AsyncFunctionDef
    scope: SourceModule
    calls: list[_Site]
    returns: list[_Site]
    parent: dict[ast.AST, ast.AST]
    state_parameter: str | None
    writes: list[tuple[ast.AST, SourceModule]]


@dataclass
class _Model:
    invoke: _Site
    binding: ast.Call
    binding_scope: SourceModule
    tools: ast.AST | None
    model_contract: str
    state_key: str
    state_update: _Site


@dataclass
class _Graph:
    construction: _Site
    compiled: _Site
    operations: list[_Site]
    qualified: str
    registrations: dict[str, _Site] = field(default_factory=dict)
    actions: dict[str, tuple[ast.AST, SourceModule]] = field(default_factory=dict)
    routes: list[dict] = field(default_factory=list)
    gaps: list[tuple[str, _Site]] = field(default_factory=list)


def _key(node, scope):
    return scope.path, id(node)


def _reachable(source, target, routes):
    pending, seen = [source], set()
    while pending:
        current = pending.pop()
        if current in seen:
            continue
        seen.add(current)
        if current == target:
            return True
        pending.extend(row["target"] for row in routes if row["source"] == current)
    return False


def _live(context):
    return not any(marker.startswith("after-terminal@") for marker in context)


def _compatible(left, right):
    branches = {}
    for marker in (*left, *right):
        if marker.startswith(("if:body@", "if:else@")):
            choice, line = marker.split("@", 1)
            if line in branches and branches[line] != choice:
                return False
            branches[line] = choice
    return True


def _constant_truth(node):
    try:
        return bool(ast.literal_eval(node))
    except (ValueError, TypeError, SyntaxError, RecursionError):
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            value = _constant_truth(node.operand)
            return None if value is None else not value
        return None


def _terminates(statement):
    if isinstance(statement, (ast.Return, ast.Raise, ast.Break, ast.Continue)):
        return True
    if isinstance(statement, ast.If):
        choice = _constant_truth(statement.test)
        branches = ([statement.body] if choice is True else [statement.orelse]
                    if choice is False else [statement.body, statement.orelse])
        return all(any(_terminates(part) for part in branch) for branch in branches)
    return False


def _known_dead(node, parents):
    child = node
    while child in parents:
        parent = parents[child]
        if isinstance(parent, (ast.If, ast.While)):
            choice = _constant_truth(parent.test)
            if choice is False and child in parent.body:
                return True
            if isinstance(parent, ast.If) and choice is True and child in parent.orelse:
                return True
        if isinstance(parent, (ast.For, ast.AsyncFor)) and child in parent.body:
            try:
                iterable = ast.literal_eval(parent.iter)
            except (ValueError, TypeError, SyntaxError, RecursionError):
                iterable = None
            if type(iterable) in {list, tuple, dict, set, str, bytes} and not iterable:
                return True
        for _, siblings in ast.iter_fields(parent):
            if isinstance(siblings, list) and child in siblings:
                if any(isinstance(previous, ast.stmt) and _terminates(previous)
                       for previous in siblings[:siblings.index(child)]):
                    return True
        child = parent
    return False


def _capture(builder, module, *, function=None):
    """Reuse assignment-time lexical views, retaining returned-value sites."""
    from asm.agents import _Walker, _view

    calls, returns, writes = [], [], []
    parent = {child: node for node in ast.walk(function or module.tree)
              for child in ast.iter_child_nodes(node)}

    def on_call(call, scope, qualname, context, ancestors):
        if not _known_dead(call, parent):
            calls.append(_Site(call, scope, qualname, context, ancestors))

    class Capture(_Walker):
        def expression(self, node, scope, qualname, context, ancestors):
            if (node is not None and isinstance(parent.get(node), ast.Return)
                    and not _known_dead(node, parent)):
                returns.append(_Site(node, _view(scope), qualname, context, ancestors))
            super().expression(node, scope, qualname, context, ancestors)

        def bind(self, scope, statement):
            if (isinstance(statement, (ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Delete))
                    and not _known_dead(statement, parent)):
                targets = statement.targets if isinstance(statement, (ast.Assign, ast.Delete)) else [statement.target]
                for target in targets:
                    writes.append((target, _view(scope)))
            return super().bind(scope, statement)

    walker = Capture(builder, on_call, lambda *_: None)
    if function is not None:
        scope = walker.function_scope(function, module)
        walker.block(function.body, scope, function.name, (), (), descend=False)
    else:
        scope = SourceModule(module.tree, module.display, module.path, {}, {}, builder.loader)
        scope.agent_values = {}
        scope.snapshot_factory = True
        scope.snapshot_local_names = set()
        scope.snapshot_global_module = None
        scope.snapshot_initializers = []
        scope.snapshot_effect_nodes = None
        walker.block(module.tree.body, scope, "<module>", (), ())
    return calls, returns, writes, parent


def _trace(builder, expression, scope, predicate, *, depth=0, seen=None):
    """Follow supported value aliases, not control flow or arbitrary calls."""
    if expression is None or depth > MAX_DEPTH:
        return False
    seen = set() if seen is None else seen
    marker = (id(expression), id(scope))
    if marker in seen:
        return False
    seen.add(marker)
    if predicate(expression, scope):
        return True
    if isinstance(expression, ast.IfExp):
        from asm.configuration import UNKNOWN, known_value
        choice = known_value(builder, expression.test, scope)
        if choice is not UNKNOWN:
            return _trace(builder, expression.body if choice else expression.orelse, scope,
                          predicate, depth=depth + 1, seen=seen)
    if isinstance(expression, (ast.Name, ast.Attribute)):
        resolved, origin = builder._resolve(expression, scope)
        if resolved is not None and resolved is not expression:
            if _trace(builder, resolved, origin, predicate, depth=depth + 1, seen=seen):
                return True
    if isinstance(expression, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
        return False
    return any(_trace(builder, child, scope, predicate, depth=depth + 1, seen=seen)
               for child in ast.iter_child_nodes(expression))


def _state_keys(builder, expression, scope, parameter):
    keys = set()

    def state_alias(base, origin, depth=0):
        if not isinstance(base, ast.Name) or depth > MAX_DEPTH:
            return False
        captured = getattr(origin, "agent_values", {}).get(base.id)
        if captured is not None:
            return state_alias(*captured, depth + 1)
        return base.id == parameter

    def is_read(node, origin):
        base, key = None, None
        if isinstance(node, ast.Subscript):
            base, key = node.value, node.slice
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
              and node.func.attr == "get" and node.args):
            base, key = node.func.value, node.args[0]
        if state_alias(base, origin):
            value = builder._literal(key, origin)
            if isinstance(value, str):
                keys.add(value)
        return False

    _trace(builder, expression, scope, is_read)
    return keys


def _state_tool_calls(builder, expression, scope, function, key):
    return _trace(builder, expression, scope, lambda node, origin:
        isinstance(node, ast.Attribute) and node.attr == "tool_calls" and
        key in _state_keys(builder, node.value, origin, function.state_parameter))


def _model_binding(builder, expression, scope, depth=0, seen=None):
    if depth > MAX_DEPTH:
        return None
    seen = set() if seen is None else seen
    node, origin = builder._resolve(expression, scope)
    marker = _key(node, origin)
    if marker in seen or not isinstance(node, ast.Call):
        return None
    seen.add(marker)
    qualified = builder._qualified(node.func, origin)
    if qualified in _CHAT_MODELS:
        return qualified, None, origin, None
    if isinstance(node.func, ast.Attribute) and node.func.attr in _MODEL_WRAPPERS | {"bind_tools"}:
        result = _model_binding(builder, node.func.value, origin, depth + 1, seen)
        if result is None:
            return None
        contract, binding, binding_scope, tools = result
        if node.func.attr == "bind_tools":
            if binding is not None or any(k.arg is None for k in node.keywords):
                return None
            return contract, node, origin, call_kwargs(node).get("tools", node.args[0] if node.args else None)
        # Unknown fallbacks can replace the verified model altogether.
        if node.func.attr == "with_fallbacks":
            return None
        return contract, binding, binding_scope, tools
    return None


def _return_updates(builder, returned):
    node, scope = builder._resolve(returned.node, returned.scope)
    if isinstance(node, ast.Call) and builder._qualified(node.func, scope) in _COMMANDS:
        node, scope = builder._resolve(call_kwargs(node).get("update"), scope)
    if not isinstance(node, ast.Dict):
        return []
    # Python dictionaries retain the final value of a repeated key. An
    # unresolved spread/key may overwrite any preceding field; later literal
    # fields remain inspectable because they overwrite that unknown value.
    effective = {}
    for key, value in zip(node.keys, node.values):
        literal = builder._literal(key, scope) if key is not None else None
        if isinstance(literal, str):
            effective[literal] = value
        elif key is None or not isinstance(key, ast.Constant):
            effective.clear()
    return [(key, value, scope) for key, value in effective.items()]


def _function_facts(builder, action, scope):
    node, origin = builder._resolve(action, scope)
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return None
    # Unknown decorators may replace both the callable and its routing.
    if node.decorator_list:
        return None
    parameters = [*node.args.posonlyargs, *node.args.args]
    state = parameters[0].arg if parameters else None
    calls, returns, writes, parent = _capture(builder, origin, function=node)
    if state is None or any(isinstance(part, ast.Name) and part.id == state
                            for target, _ in writes for part in ast.walk(target)):
        return None
    return _Function(node, origin, calls, returns, parent, state, writes)


def _models(builder, function, mutations, all_calls):
    result = []
    for site in function.calls:
        call = site.node
        if (not _live(site.context) or not isinstance(call.func, ast.Attribute)
                or call.func.attr not in {"invoke", "ainvoke"}):
            continue
        binding = _model_binding(builder, call.func.value, site.scope)
        if binding is None or binding[1] is None:
            continue
        contract, bound, origin, tools = binding
        if any(taint == contract or taint.startswith(contract + ".")
               for taint in builder.qualified_taints):
            continue
        model_keys = set()
        expression, mscope = call.func.value, site.scope
        for _ in range(MAX_DEPTH):
            model_object, mscope = builder._resolve(expression, mscope)
            model_keys.add(_key(model_object, mscope))
            if not isinstance(model_object, ast.Call) or not isinstance(model_object.func, ast.Attribute):
                break
            expression = model_object.func.value
        if any(isinstance(target, (ast.Attribute, ast.Subscript)) and
               _trace(builder, target.value, mscope, lambda node, origin:
                      _key(*builder._resolve(node, origin)) in model_keys)
               for target, mscope in [*mutations, *function.writes]):
            continue
        escaped = False
        for other in [*all_calls, *function.calls]:
            if any(_key(*builder._resolve(arg, other.scope)) in model_keys
                   for arg in [*other.node.args, *(kw.value for kw in other.node.keywords)]):
                escaped = True
                break
            if (isinstance(other.node.func, ast.Attribute) and
                    _key(*builder._resolve(other.node.func.value, other.scope)) in model_keys and
                    other.node.func.attr not in {"invoke", "ainvoke", "bind_tools", "with_retry", "with_config", "with_structured_output"}):
                escaped = True
                break
        if escaped:
            continue
        inventory, inventory_complete, _ = _literal_inventory(builder, tools, origin)
        if inventory_complete and not inventory:
            continue
        fields = set()
        for arg in [*call.args, *(kw.value for kw in call.keywords if kw.arg == "input")]:
            fields.update(_state_keys(builder, arg, site.scope, function.state_parameter))
        for returned in function.returns:
            if not _live(returned.context) or not _compatible(site.context, returned.context):
                continue
            for key, value, scope in _return_updates(builder, returned):
                if key not in fields:
                    continue
                if _trace(builder, value, scope, lambda node, _origin: node is call):
                    result.append(_Model(site, bound, origin, tools, contract, key, returned))
    unique = {(id(item.invoke.node), id(item.binding), item.state_key): item for item in result}
    return list(unique.values())


def _tool_field(builder, function, key):
    if not any(_state_tool_calls(builder, site.node, site.scope, function, key)
               for site in function.calls):
        # A pure name/subscript expression need not contain a call.
        for node in builder._body_nodes(function.node.body):
            if isinstance(node, ast.Attribute) and node.attr == "tool_calls":
                # Invocation-time scopes are needed for aliases such as
                # last_message = state["messages"][-1].
                if any(_state_tool_calls(builder, node, site.scope, function, key)
                       for site in function.calls):
                    break
        else:
            return False
    return any(key == field for returned in function.returns if _live(returned.context)
               for field, _, _ in _return_updates(builder, returned)) and any(
        builder._qualified(site.node.func, site.scope) in _TOOL_MESSAGES
        for site in function.calls if _live(site.context))


def _literal_inventory(builder, expression, scope, *, depth=0):
    """Resolve a literal inventory without treating bind_tools as a mutation.

    Actual mutation/escape checks are performed against the captured call sites
    and assignments before using this inventory for executable ownership.
    """
    if expression is None or depth > MAX_DEPTH:
        return [], False, []
    value, origin = builder._resolve(expression, scope)
    if isinstance(value, (ast.List, ast.Tuple)):
        entries, complete, containers = [], True, [(value, origin)]
        for item in value.elts:
            if isinstance(item, ast.Starred):
                more, ok, nested = _literal_inventory(builder, item.value, origin, depth=depth + 1)
                entries += more
                complete &= ok
                containers += nested
            else:
                entries.append((item, origin))
        return entries, complete, containers
    if isinstance(value, ast.BinOp) and isinstance(value.op, ast.Add):
        left, ok_a, ca = _literal_inventory(builder, value.left, origin, depth=depth + 1)
        right, ok_b, cb = _literal_inventory(builder, value.right, origin, depth=depth + 1)
        return left + right, ok_a and ok_b, ca + cb
    return [], False, []


def _inventory_safe(builder, containers, calls, writes):
    keys = {_key(node, scope) for node, scope in containers}

    def refers(expression, scope):
        node, origin = builder._resolve(expression, scope)
        return _key(node, origin) in keys

    for target, scope in writes:
        if isinstance(target, (ast.Subscript, ast.Attribute)) and refers(target.value, scope):
            return False
    for site in calls:
        call = site.node
        function, _ = builder._resolve(call.func, site.scope)
        if isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
            # A local initializer/helper may mutate a module-held inventory
            # without receiving it as an argument. No interprocedural effect
            # summary is available at this boundary.
            return False
        if isinstance(call.func, ast.Attribute) and refers(call.func.value, site.scope):
            return False
        if not any(refers(arg, site.scope) for arg in [*call.args, *(kw.value for kw in call.keywords)]):
            continue
        if builder._qualified(call.func, site.scope) in TOOL_NODES:
            continue
        if (isinstance(call.func, ast.Attribute) and call.func.attr == "bind_tools"
                and _model_binding(builder, call, site.scope) is not None):
            continue
        # Read-only builtins are admitted only when they have no local binding.
        if isinstance(call.func, ast.Name) and call.func.id in {"len", "tuple"}:
            if call.func.id not in site.scope.symtab and call.func.id not in site.scope.imports:
                continue
        return False
    return True


def _same_inventory(builder, left, right):
    if len(left) != len(right):
        return False
    return sorted(_key(*builder._resolve(node, scope)) for node, scope in left) == sorted(
        _key(*builder._resolve(node, scope)) for node, scope in right)


def _dispatch_inventory(builder, action, origin, function, key):
    """Return the executable list only for ToolNode or a literal name map."""
    node, scope = builder._resolve(action, origin)
    if isinstance(node, ast.Call) and builder._qualified(node.func, scope) in TOOL_NODES:
        kwargs = call_kwargs(node)
        messages_key = builder._literal(kwargs["messages_key"], scope) if "messages_key" in kwargs else "messages"
        if messages_key != key or any(keyword.arg is None for keyword in node.keywords):
            return None
        expression = kwargs.get("tools", node.args[0] if node.args else None)
        return expression, scope, builder._ev(scope, node), "ToolNode", []
    if function is None or not _tool_field(builder, function, key):
        return None
    for site in function.calls:
        call = site.node
        if (not _live(site.context) or not isinstance(call.func, ast.Attribute)
                or call.func.attr not in {"invoke", "ainvoke"}):
            continue
        receiver, rscope = builder._resolve(call.func.value, site.scope)
        if not isinstance(receiver, ast.Subscript):
            continue
        mapping, mscope = builder._resolve(receiver.value, rscope)
        if not isinstance(mapping, ast.DictComp) or len(mapping.generators) != 1:
            continue
        generator = mapping.generators[0]
        if (generator.ifs or generator.is_async or not isinstance(generator.target, ast.Name)
                or not isinstance(mapping.value, ast.Name) or mapping.value.id != generator.target.id
                or not isinstance(mapping.key, ast.Attribute) or mapping.key.attr != "name"
                or not isinstance(mapping.key.value, ast.Name) or mapping.key.value.id != generator.target.id):
            continue
        # The name lookup must be selected by a tool call in this function's
        # own state channel, not by an unrelated argument or configuration.
        index, iscope = builder._resolve(receiver.slice, rscope)
        if not isinstance(index, ast.Subscript) or builder._literal(index.slice, iscope) != "name":
            continue
        if not isinstance(index.value, ast.Name):
            continue
        cursor = call
        while cursor in function.parent:
            cursor = function.parent[cursor]
            if (isinstance(cursor, (ast.For, ast.AsyncFor)) and isinstance(cursor.target, ast.Name)
                    and cursor.target.id == index.value.id
                    and _state_tool_calls(builder, cursor.iter, site.scope, function, key)):
                return generator.iter, mscope, sorted(set(builder._ev(mscope, mapping) +
                       builder._ev(site.scope, call) + builder._ev(site.scope, cursor))), "literal_name_map", [(mapping, mscope)]
    return None


def _collect_graph(builder, construction, compiled, sites):
    operations = [site for site in sites if site.node is not compiled.node and
                  site.qualname == compiled.qualname and
                  (getattr(site.node, "end_lineno", site.node.lineno), getattr(site.node, "end_col_offset", 0)) <
                  (compiled.node.lineno, compiled.node.col_offset) and
                  isinstance(site.node.func, ast.Attribute) and
                  _key(*builder._resolve(site.node.func.value, site.scope)) == _key(construction.node, construction.scope)]
    graph = _Graph(construction, compiled, operations, builder._qualified(construction.node.func, construction.scope))
    names = set()
    for site in operations:
        call = site.node
        if site.context != compiled.context:
            graph.gaps.append(("NATIVE_CONDITIONAL_GRAPH_MUTATION", site))
            continue
        if call.func.attr != "add_node":
            continue
        kw = call_kwargs(call)
        name_expr = call.args[0] if call.args else kw.get("node")
        action = call.args[1] if len(call.args) > 1 else kw.get("action")
        name = builder._literal(name_expr, site.scope)
        if action is None and isinstance(name_expr, (ast.Name, ast.Attribute)):
            resolved, _ = builder._resolve(name_expr, site.scope)
            if isinstance(resolved, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name, action = resolved.name, name_expr
        if not isinstance(name, str) or action is None:
            graph.gaps.append(("NATIVE_NODE_BINDING_UNRESOLVED", site))
            continue
        if name in names:
            graph.registrations.pop(name, None)
            graph.actions.pop(name, None)
            graph.gaps.append(("NATIVE_DUPLICATE_NODE_BINDING", site))
            continue
        names.add(name)
        graph.registrations[name] = site
        graph.actions[name] = action, site.scope

    def edge(source, target, site, kind):
        if not isinstance(source, str) or not isinstance(target, str):
            graph.gaps.append(("NATIVE_ROUTE_UNRESOLVED", site))
            return
        if source not in {"__start__", *graph.actions} or target not in {"__end__", *graph.actions}:
            graph.gaps.append(("NATIVE_ROUTE_ENDPOINT_UNRESOLVED", site))
            return
        graph.routes.append({"source": source, "target": target, "basis": kind,
                             "conditions": list(site.context), "evidence_ids": builder._ev(site.scope, site.node)})

    for site in operations:
        if site.context != compiled.context:
            continue
        call, kw = site.node, call_kwargs(site.node)
        method = call.func.attr
        args = list(call.args)
        if method == "set_entry_point":
            args.insert(0, ast.Constant(value="__start__"))
        elif method == "set_finish_point":
            args.append(ast.Constant(value="__end__"))
        if method in {"add_edge", "set_entry_point", "set_finish_point"}:
            if len(args) != 2:
                graph.gaps.append(("NATIVE_ROUTE_UNRESOLVED", site))
                continue
            edge(*(builder._literal(arg, site.scope) for arg in args), site, "literal_edge")
        elif method == "add_conditional_edges":
            source = builder._literal(args[0] if args else kw.get("source"), site.scope)
            mapping, mscope = builder._resolve(args[2] if len(args) > 2 else kw.get("path_map"), site.scope)
            path = args[1] if len(args) > 1 else kw.get("path")
            route_function, route_scope = builder._resolve(path, site.scope)
            possible = None
            if isinstance(route_function, (ast.FunctionDef, ast.AsyncFunctionDef)) and not route_function.decorator_list:
                _, returned, _, _ = _capture(builder, route_scope, function=route_function)
                values = [builder._literal(item.node, item.scope) for item in returned if _live(item.context)]
                if all(type(value) in {str, int, bool} for value in values):
                    possible = set(values)
            if isinstance(mapping, ast.Dict):
                for condition, target in zip(mapping.keys, mapping.values):
                    if possible is not None and builder._literal(condition, mscope) not in possible:
                        continue
                    edge(source, builder._literal(target, mscope), site, "conditional_path_map")
            elif isinstance(mapping, (ast.List, ast.Tuple)):
                for target in mapping.elts:
                    if possible is not None and builder._literal(target, mscope) not in possible:
                        continue
                    edge(source, builder._literal(target, mscope), site, "conditional_path_map")
            else:
                graph.gaps.append(("NATIVE_CONDITIONAL_ROUTE_UNRESOLVED", site))
            graph.gaps.append(("NATIVE_ROUTE_DECISION_NOT_EVALUATED", site))
        elif method != "add_node":
            graph.gaps.append(("NATIVE_GRAPH_OPERATION_UNMODELED", site))

    functions = {}
    for name, (action, origin) in graph.actions.items():
        function = _function_facts(builder, action, origin)
        if function is None:
            continue
        functions[name] = function
        for returned in function.returns:
            if not _live(returned.context):
                continue
            value, scope = builder._resolve(returned.node, returned.scope)
            if not isinstance(value, ast.Call) or builder._qualified(value.func, scope) not in _COMMANDS:
                continue
            kw = call_kwargs(value)
            if "graph" in kw:
                graph.gaps.append(("NATIVE_PARENT_COMMAND_ROUTING_UNMODELED", returned))
                continue
            destination = builder._literal(kw.get("goto"), scope)
            if isinstance(destination, str):
                edge(name, destination, returned, "returned_command")
            elif "goto" in kw:
                graph.gaps.append(("NATIVE_COMMAND_ROUTE_UNRESOLVED", returned))
    return graph, functions


def _delegation_candidates(builder, handlers, functions, module, calls):
    compiled = {_key(site.node, site.scope): site for site in calls
                if isinstance(site.node.func, ast.Attribute) and site.node.func.attr == "compile" and
                isinstance((value := builder._resolve(site.node.func.value, site.scope)[0]), ast.Call) and
                builder._qualified(value.func, builder._resolve(site.node.func.value, site.scope)[1]) in STATE_GRAPHS}
    rows = []
    for name, _ in handlers:
        function = functions.get(name)
        if function is None:
            continue
        for site in function.calls:
            call = site.node
            if (not isinstance(call.func, ast.Attribute) or call.func.attr not in {"invoke", "ainvoke"}
                    or not _live(site.context)):
                continue
            target = compiled.get(_key(*builder._resolve(call.func.value, site.scope)))
            status = "resolved_source_reference"
            if target is None and isinstance(call.func.value, ast.Name):
                # The declaration scanner deliberately does not freeze future
                # global bindings into a function. Record a matching final
                # source declaration only as a candidate, not as A_2 proof.
                target = compiled.get(_key(*builder._resolve(call.func.value, module)))
                status = "unresolved_late_binding"
            if target is not None:
                rows.append({"handler": name, "target_expression": expr_text(call.func.value),
                    "binding_status": status, "conditions": list(site.context),
                    "relationship_status": "unresolved",
                    "evidence_ids": sorted(set(builder._ev(site.scope, call) + builder._ev(target.scope, target.node)))})
    return rows


def discover_native_agents(builder, module, relative, *, select=None):
    """Return ``(definitions, diagnostics, handled_constructor_lines)``.

    Call before selection validation in :func:`asm.agents.analyze_agents`.
    Only recognized source constructors are included in ``handled``. A graph
    that fails this bounded contract is unknown coverage, never zero agents.
    """
    from asm.agents import AgentDefinition, _identity

    calls, _, writes, _ = _capture(builder, module)
    constructions = {_key(site.node, site.scope): site for site in calls
                     if builder._qualified(site.node.func, site.scope) in STATE_GRAPHS and _live(site.context)}
    if len(constructions) > 256:
        raise ValueError("agent source exceeds the 256 native construction-site bound")
    definitions, diagnostics, handled = [], [], set()
    ordinals = {}
    for compiled in calls:
        call = compiled.node
        if not isinstance(call.func, ast.Attribute) or call.func.attr != "compile" or not _live(compiled.context):
            continue
        resolved = _key(*builder._resolve(call.func.value, compiled.scope))
        construction = constructions.get(resolved)
        if construction is None or construction.qualname != compiled.qualname:
            continue
        # Instance method monkeypatches and graph escapes invalidate the
        # native construction contract instead of silently retaining a core.
        mutated = any(isinstance(target, (ast.Attribute, ast.Subscript)) and
                      _trace(builder, target.value, scope, lambda node, origin:
                             _key(*builder._resolve(node, origin)) == resolved) for target, scope in writes)
        escaped = any(site.node is not call and any(
            _key(*builder._resolve(arg, site.scope)) == resolved
            for arg in [*site.node.args, *(kw.value for kw in site.node.keywords)]) for site in calls)
        if mutated or escaped or builder._qualified(construction.node.func, construction.scope) not in STATE_GRAPHS:
            diagnostics.append(Diagnostic(UNRESOLVED, compiled.qualname, "native-agent", "StateGraph",
                "NATIVE_GRAPH_BINDING_MAY_BE_MUTATED", relative, construction.node.lineno))
            continue
        graph, functions = _collect_graph(builder, construction, compiled, calls)
        for name, function in list(functions.items()):
            if any(isinstance(target, (ast.Attribute, ast.Subscript)) and
                   _key(*builder._resolve(target.value, scope)) == _key(function.node, function.scope)
                   for target, scope in writes):
                functions.pop(name)
                graph.gaps.append(("NATIVE_NODE_CALLABLE_MAY_BE_MUTATED", graph.registrations[name]))
        models = {name: found for name, function in functions.items()
                  if (found := _models(builder, function, writes, calls))}
        recognized = []
        for name, candidates in models.items():
            if len(candidates) != 1:
                graph.gaps.append(("NATIVE_MULTIPLE_MODEL_BINDINGS_UNRESOLVED", graph.registrations[name]))
                continue
            if not _reachable("__start__", name, graph.routes):
                continue
            # A graph with multiple cognitive cores in one feedback component
            # requires an ownership decision this bounded recognizer abstains on.
            if any(other != name and _reachable(name, other, graph.routes) and _reachable(other, name, graph.routes)
                   for other in models):
                graph.gaps.append(("NATIVE_MULTIPLE_CORE_OWNERSHIP_UNRESOLVED", graph.registrations[name]))
                continue
            for model in candidates:
                handlers = []
                for tool_name, (action, origin) in graph.actions.items():
                    if tool_name == name or not (_reachable(name, tool_name, graph.routes) and _reachable(tool_name, name, graph.routes)):
                        continue
                    dispatcher = _dispatch_inventory(builder, action, origin, functions.get(tool_name), model.state_key)
                    if dispatcher is not None or (tool_name in functions and _tool_field(builder, functions[tool_name], model.state_key)):
                        handlers.append((tool_name, dispatcher))
                if handlers:
                    recognized.append((name, model, handlers))
                    break
        if not recognized:
            diagnostics.extend(Diagnostic(UNMODELED, compiled.qualname, "native-agent", "StateGraph",
                reason, relative, getattr(site.node, "lineno", construction.node.lineno))
                for reason, site in graph.gaps)
            diagnostics.append(Diagnostic(UNMODELED, compiled.qualname, "native-agent", "StateGraph",
                "NATIVE_GRAPH_AGENT_CORE_NOT_PROVEN", relative, construction.node.lineno))
            continue
        for name, model, handlers in recognized:
            ordinals[compiled.qualname] = ordinals.get(compiled.qualname, 0) + 1
            ident = f"{relative}:{compiled.qualname}#native{ordinals[compiled.qualname]}"
            if select is not None and select not in {compiled.qualname, ident}:
                continue
            handled.add(construction.node.lineno)
            evidence = sorted(set(builder._ev(construction.scope, construction.node) +
                builder._ev(compiled.scope, compiled.node) + builder._ev(model.invoke.scope, model.invoke.node) +
                builder._ev(model.binding_scope, model.binding) + builder._ev(model.state_update.scope, model.state_update.node)))
            builder._node(ident, "agent", name, {"framework": "langgraph", "constructor": "StateGraph.native_agent"}, evidence)
            builder._cover(ident, "native_core", "complete", "VERIFIED_MODEL_TOOL_STATE_FEEDBACK", evidence)
            builder._gap(ident, "routing", "NATIVE_RUNTIME_ROUTE_REACHABILITY_NOT_ASSESSED", evidence)
            builder._gap(ident, "approval", "NATIVE_HANDLER_APPROVAL_NOT_PROVEN", evidence)
            builder._retention_options(compiled.node, compiled.scope, ident)
            if getattr(compiled.scope, "agent_configuration_invalidated", False):
                builder._gap(ident, "configuration", "SUPPLIED_CONFIGURATION_MAY_BE_MUTATED",
                             compiled.scope.agent_configuration_invalidation_evidence)
            approval_candidates = []
            for handler, _ in handlers:
                if handler not in functions:
                    continue
                for site in functions[handler].calls:
                    if builder._qualified(site.node.func, site.scope) == "langgraph.types.interrupt":
                        refs = builder._ev(site.scope, site.node)
                        approval_candidates.append({"handler": handler, "mechanism": "interrupt",
                            "conditions": list(site.context), "status": "gate_coverage_unresolved", "evidence_ids": refs})
                        builder._gap(ident, "approval", "NATIVE_INTERRUPT_NOT_TOOL_APPROVAL_PROOF", refs)
            for option in ("interrupt_before", "interrupt_after"):
                expression = call_kwargs(compiled.node).get(option)
                if expression is not None:
                    refs = builder._ev(compiled.scope, expression)
                    approval_candidates.append({"mechanism": option, "status": "gate_coverage_unresolved", "evidence_ids": refs})
                    builder._gap(ident, "approval", "NATIVE_GRAPH_INTERRUPT_NOT_TOOL_APPROVAL_PROOF", refs)
            for reason, site in graph.gaps:
                builder._gap(ident, "routing", reason, builder._ev(site.scope, site.node))
            entries, complete, containers = _literal_inventory(builder, model.tools, model.binding_scope)
            owned, dispatch_evidence = False, []
            for _, dispatch in handlers:
                if dispatch is None:
                    continue
                expression, origin, ev, _, dispatch_containers = dispatch
                other, other_complete, other_containers = _literal_inventory(builder, expression, origin)
                if complete and other_complete and _same_inventory(builder, entries, other):
                    callables = [builder._resolve(entry, origin) for entry, origin in entries]
                    guarded = containers + other_containers + dispatch_containers + [
                        (node, origin) for node, origin in callables if node is not None]
                    if _inventory_safe(builder, guarded, calls, writes):
                        owned = True
                        dispatch_evidence += ev
                    else:
                        keys = {_key(node, origin) for node, origin in guarded}
                        mutation_refs = [ref for target, scope in writes
                            if isinstance(target, (ast.Attribute, ast.Subscript)) and
                            _key(*builder._resolve(target.value, scope)) in keys
                            for ref in builder._ev(scope, target)]
                        builder._gap(ident, "tools", "NATIVE_TOOL_DISPATCH_OR_CALLABLE_MAY_BE_MUTATED",
                                     sorted(set(ev + mutation_refs)))
                elif complete and other_complete:
                    builder._gap(ident, "tools", "NATIVE_MODEL_EXECUTOR_TOOL_MISMATCH", ev)
            if owned:
                # The synthetic sequence preserves each actual element and its
                # lexical origin, but cannot be mistaken for an arbitrary
                # mutation of the original list by bind_tools itself.
                from asm.agents import _view
                scope = _view(model.binding_scope)
                scope.agent_values = dict(getattr(scope, "agent_values", {}))
                values = []
                for number, (entry, origin) in enumerate(entries):
                    alias = f"__asm_native_owned_tool_{number}"
                    scope.agent_values[alias] = (entry, origin)
                    values.append(ast.copy_location(ast.Name(id=alias, ctx=ast.Load()), entry))
                inventory = ast.copy_location(ast.List(elts=values, ctx=ast.Load()), model.binding)
                builder._tools(inventory, scope, ident, {}, False, sorted(set(evidence + dispatch_evidence)))
                for reference in builder.tool_references.get(ident, []):
                    alias = reference.get("name", "")
                    if alias.startswith("__asm_native_owned_tool_"):
                        entry, origin = entries[int(alias.rsplit("_", 1)[-1])]
                        reference["name"] = expr_text(entry)
                        reference["evidence_ids"] = builder._ev(origin, entry)
            else:
                builder._gap(ident, "tools", "NATIVE_EXECUTABLE_TOOL_INVENTORY_UNRESOLVED", builder._ev(model.binding_scope, model.binding))
            delegations = _delegation_candidates(builder, handlers, functions, module, calls)
            for delegation in delegations:
                builder._gap(ident, "delegation", "NATIVE_DELEGATION_NOT_MODELED", delegation["evidence_ids"])
            identity, coverage, witnesses = _identity(builder, ident, relative, construction.node.lineno)
            composite = identity[ident]
            composite.metadata.update({
                "basis": "source_native_agent_definition",
                "core_basis": "import-verified model binding, message-state update and tool-feedback routes",
                "response_channel_basis": "compiled graph definition return interface; deployment boundary not assessed",
                "native_graph": {
                    "model_node": name,
                    "handler_nodes": [handler for handler, _ in handlers],
                    "model_contract": model.model_contract,
                    "message_state_field": model.state_key,
                    "constructor_evidence_ids": builder._ev(construction.scope, construction.node),
                    "compile_evidence_ids": builder._ev(compiled.scope, compiled.node),
                    "model_evidence_ids": builder._ev(model.invoke.scope, model.invoke.node),
                    "state_update_evidence_ids": builder._ev(model.state_update.scope, model.state_update.node),
                    "routes": graph.routes,
                    "tool_dispatch": "resolved_literal_inventory" if owned else "unresolved",
                    "tool_dispatch_evidence_ids": sorted(set(dispatch_evidence)),
                    "model_tool_expression": expr_text(model.tools) if model.tools is not None else "<unresolved>",
                    "model_tool_references": [{"expression": expr_text(entry),
                        "evidence_ids": builder._ev(origin, entry), "status": "declared_model_binding"}
                        for entry, origin in entries],
                    "delegation_candidates": delegations,
                    "approval_candidates": approval_candidates,
                },
            })
            all_refs = set(evidence)
            for row in graph.routes:
                all_refs.update(row["evidence_ids"])
            all_refs.update(dispatch_evidence)
            for entry, origin in entries:
                all_refs.update(builder._ev(origin, entry))
            witnesses = {row["id"]: row for row in witnesses}
            witnesses.update({ref: builder.evidence[ref] for ref in all_refs})
            definition = AgentDefinition(ident, relative, construction.node.lineno, compiled.qualname,
                graph.qualified, "langgraph", bool(compiled.context), compiled.context,
                identity, list(witnesses.values()), coverage)
            definitions.append(definition)
    return definitions, diagnostics, handled
