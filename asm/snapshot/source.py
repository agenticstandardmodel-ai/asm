"""Bounded, source-only application discovery for versioned snapshots.

This module deliberately recognizes a small set of Python construction
patterns. It never imports a project, evaluates an expression, or treats a
function's name as proof of its effect. The old extract adapters remain
independent, preserving their public output contract.
"""

from __future__ import annotations

import ast
import hashlib
import json
from pathlib import Path

from asm.extraction.ast_utils import call_kwargs, tool_function_info
from asm.extraction.classify import classify_operation, classify_substrate, resolve_operation
from asm.extraction.references import MAX_DEPTH, ModuleLoader, ReferenceResolver, SourceModule


CONSTRUCTORS = {
    "langchain.agents.create_agent": "langchain",
    "langchain.agents.factory.create_agent": "langchain",
    "langgraph.prebuilt.create_react_agent": "langgraph",
    "langgraph.prebuilt.chat_agent_executor.create_react_agent": "langgraph",
    "deepagents.create_deep_agent": "deepagents",
    "deepagents.graph.create_deep_agent": "deepagents",
}
STATE_GRAPHS = {"langgraph.graph.StateGraph", "langgraph.graph.state.StateGraph"}
TOOL_NODES = {"langgraph.prebuilt.ToolNode", "langgraph.prebuilt.tool_node.ToolNode"}
GATES = {
    "langchain.agents.middleware.HumanInTheLoopMiddleware",
    "langchain.agents.middleware.human_in_the_loop.HumanInTheLoopMiddleware",
}
TOOL_DECORATORS = {"langchain_core.tools.tool", "langchain_core.tools.convert.tool", "langchain.tools.tool"}
BACKENDS = {
    "deepagents.backends.StateBackend": "state",
    "deepagents.backends.state.StateBackend": "state",
    "deepagents.backends.FilesystemBackend": "filesystem",
    "deepagents.backends.filesystem.FilesystemBackend": "filesystem",
    "deepagents.backends.StoreBackend": "store",
    "deepagents.backends.store.StoreBackend": "store",
    "deepagents.backends.CompositeBackend": "composite",
    "deepagents.backends.composite.CompositeBackend": "composite",
}
WRITES = {
    "append", "extend", "add", "update", "insert", "clear", "pop", "remove",
    "discard", "write_text", "write_bytes", "unlink",
}


class _Loader(ModuleLoader):
    def display(self, path: str) -> str:
        try:
            return Path(path).resolve().relative_to(self.root).as_posix()
        except ValueError:
            return "<outside-root>"


class _Builder:
    def __init__(self, root: Path, config: dict):
        self.root = root.resolve()
        self.config = config
        self.app = config["application"]["id"]
        entry = next(iter(config["application"]["entrypoints"].values()))
        self.loader = _Loader(str(self.root / entry.rsplit(":", 1)[0]), str(self.root))
        self.nodes: dict[str, dict] = {}
        self.edges: list[dict] = []
        self.facts: list[dict] = []
        self.coverage: list[dict] = []
        self.evidence: dict[str, dict] = {}
        self.frameworks: set[str] = set()
        self.active: set[tuple[str, int]] = set()
        self.targets: dict[str, tuple[ast.AST | None, SourceModule | None]] = {}
        self._node(self.app, "application", self.app)

    def _module(self, path: str) -> SourceModule | None:
        result = self.loader.load(str(self.root / path))
        if isinstance(result, str):
            return None
        result.loader = self.loader
        return result

    def _ev(self, mod: SourceModule | None, node: ast.AST | None) -> list[str]:
        if mod is None or mod.path is None or not Path(mod.path).is_file():
            return []
        relative = self.loader.display(mod.path)
        line = getattr(node, "lineno", 1)
        digest = hashlib.sha256(Path(mod.path).read_bytes()).hexdigest()
        locator = f"{relative}:{line}"
        ident = "src-" + hashlib.sha256(f"{locator}:{digest}".encode()).hexdigest()[:20]
        self.evidence[ident] = {"id": ident, "type": "source", "locator": locator, "sha256": digest}
        return [ident]

    def _node(self, ident, kind, label, attrs=None, evidence=None):
        item = {"id": ident, "kind": kind, "label": label,
                "attributes": attrs or {}, "evidence_ids": evidence or []}
        old = self.nodes.get(ident)
        if old is not None:
            if old["kind"] != kind or old["attributes"] != item["attributes"]:
                self._gap(ident, "framework", "AMBIGUOUS_LOGICAL_ID", evidence)
            old["evidence_ids"] = sorted(set(old["evidence_ids"] + item["evidence_ids"]))
            return
        self.nodes[ident] = item

    def _edge(self, source, target, relation, evidence=None, attrs=None):
        self.edges.append({"source": source, "target": target, "relation": relation,
                           "attributes": attrs or {}, "evidence_ids": evidence or []})

    def _fact(self, subject, predicate, obj, status, evidence=None, reason=None):
        item = {"subject": subject, "predicate": predicate, "object": obj,
                "kind": "declared", "status": status, "evidence_ids": evidence or []}
        if reason:
            item["reason"] = reason
        self.facts.append(item)

    def _cover(self, subject, area, status, reason, evidence=None):
        self.coverage.append({"subject": subject, "area": area, "status": status,
                              "reason": reason, "evidence_ids": evidence or []})

    def _gap(self, subject, area, reason, evidence=None):
        self._cover(subject, area, "unknown", reason, evidence)

    def _resolve(self, node, mod, depth=0, seen=None):
        """Follow bindings and local re-exports without executing a module."""
        if depth > MAX_DEPTH:
            return None, mod
        seen = set() if seen is None else seen
        key = (mod.path, id(node))
        if key in seen:
            return None, mod
        seen.add(key)
        resolver = ReferenceResolver(mod)
        if isinstance(node, ast.Name):
            found = resolver.lookup(node.id, mod)
        elif isinstance(node, ast.Attribute):
            found = resolver._attribute(node, mod)
        else:
            return node, mod
        if found.reason or found.node is None:
            return None, mod
        next_mod = found.module or mod
        next_mod.loader = self.loader
        return self._resolve(found.node, next_mod, depth + 1, seen)

    def _qualified(self, node, mod, depth=0, seen=None):
        """Imported public constructors, including aliases; never basename matching."""
        if depth > MAX_DEPTH:
            return None
        seen = set() if seen is None else seen
        key = (mod.path, id(node))
        if key in seen:
            return None
        seen.add(key)
        if isinstance(node, ast.Attribute):
            base = self._qualified(node.value, mod, depth + 1, seen)
            if base:
                return base + "." + node.attr
            resolver = ReferenceResolver(mod)
            imported = (resolver.lookup(node.value.id, mod) if isinstance(node.value, ast.Name)
                        else resolver._attribute(node.value, mod) if isinstance(node.value, ast.Attribute) else None)
            if imported is not None and imported.is_module and imported.module is not None:
                imported.module.loader = self.loader
                return self._qualified(ast.Name(id=node.attr), imported.module, depth + 1, seen)
            found, found_mod = self._resolve(node, mod)
            return self._qualified(found, found_mod, depth + 1, seen) if found is not None else None
        if not isinstance(node, ast.Name):
            return None
        binding = mod.imports.get(node.id)
        if binding:
            located = self.loader.locate(binding, mod.path)
            # A local module shadowing a framework is not that framework.
            if (not binding.level and located[0] == "error" and
                    located[1].startswith("module ") and " not found under the project root" in located[1]):
                return binding.module + ("." + binding.name if binding.name else "")
            if located[0] == "file" and binding.name:
                target_mod = self.loader.load(located[1])
                if isinstance(target_mod, SourceModule):
                    target_mod.loader = self.loader
                    return self._qualified(ast.Name(id=binding.name), target_mod, depth + 1, seen)
        found, found_mod = self._resolve(node, mod)
        if found is not None and found is not node:
            return self._qualified(found, found_mod, depth + 1, seen)
        return None

    def _literal(self, node, mod):
        node, mod = self._resolve(node, mod)
        try:
            return ast.literal_eval(node)
        except (ValueError, TypeError, SyntaxError, RecursionError):
            return None

    def _sequence(self, node, mod, depth=0):
        if depth > MAX_DEPTH:
            return [], False
        if self._mutable(node, mod):
            return [], False
        node, mod = self._resolve(node, mod)
        if self._opaque_module_effects(mod):
            return [], False
        if isinstance(node, (ast.List, ast.Tuple)):
            entries, complete = [], True
            for elt in node.elts:
                if isinstance(elt, ast.Starred):
                    more, ok = self._sequence(elt.value, mod, depth + 1)
                    entries.extend(more)
                    complete &= ok
                else:
                    entries.append((elt, mod))
            return entries, complete
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            a, ok_a = self._sequence(node.left, mod, depth + 1)
            b, ok_b = self._sequence(node.right, mod, depth + 1)
            return a + b, ok_a and ok_b
        return [], False

    def _mutable(self, expression, mod):
        """Reject tracked containers mutated or rebound anywhere in their module."""
        target, target_mod = self._resolve(expression, mod)
        if target is None:
            return True
        modules = [mod, target_mod] + [m for m in self.loader._cache.values() if isinstance(m, SourceModule)]
        checked = set()
        for candidate in modules:
            if id(candidate) in checked:
                continue
            checked.add(id(candidate))
            candidate.loader = self.loader
            for statement in candidate.tree.body:
                if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    continue
                for n in ast.walk(statement):
                    receiver = (n.func.value if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                                else n.value if isinstance(n, ast.Subscript) and isinstance(n.ctx, (ast.Store, ast.Del))
                                else n.target if isinstance(n, ast.AugAssign) else None)
                    if receiver is not None:
                        resolved, origin = self._resolve(receiver, candidate)
                        if resolved is target and origin.path == target_mod.path:
                            return True
                    if isinstance(n, ast.Call):
                        qualified = self._qualified(n.func, candidate)
                        if qualified in set(CONSTRUCTORS) | GATES | TOOL_NODES:
                            continue
                        for argument in [*n.args, *(k.value for k in n.keywords)]:
                            resolved, origin = self._resolve(argument, candidate)
                            if resolved is target and origin.path == target_mod.path:
                                return True
        for name, bound in target_mod.symtab.items():
            if bound is not target:
                continue
            writes = 0
            for statement in target_mod.tree.body:
                if isinstance(statement, ast.Assign):
                    writes += sum(isinstance(t, ast.Name) and t.id == name for t in statement.targets)
                if isinstance(statement, ast.AnnAssign) and isinstance(statement.target, ast.Name):
                    writes += statement.target.id == name
                if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    continue
                for n in ast.walk(statement):
                    if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
                        if isinstance(n.func.value, ast.Name) and n.func.value.id == name:
                            return True
                    if isinstance(n, ast.Subscript) and isinstance(n.ctx, (ast.Store, ast.Del)):
                        if isinstance(n.value, ast.Name) and n.value.id == name:
                            return True
                    if isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == name:
                        return True
            if writes > 1:
                return True
        return False

    def build(self):
        for name, target in self.config.get("targets", {}).items():
            ident = f"{self.app}:target:{name}"
            path, symbol = target["symbol"].rsplit(":", 1)
            mod = self._module(path)
            node, origin = self._resolve(ast.parse(symbol, mode="eval").body, mod) if mod else (None, None)
            self.targets[ident] = (node, origin)
            ev = self._ev(origin, node)
            self._node(ident, "state_target", name, {"kind": target.get("kind", "application_record")}, ev)
            if node is None:
                self._gap(ident, "effects", "UNRESOLVED_TARGET", ev)
        for label, entry in self.config["application"]["entrypoints"].items():
            path, symbol = entry.rsplit(":", 1)
            mod = self._module(path)
            ident = f"{self.app}:{label}"
            if mod is None:
                self._node(ident, "agent", label, {"resolution": "unknown"})
                self._gap(ident, "framework", "ENTRYPOINT_NOT_READABLE")
            else:
                self._component(ast.parse(symbol, mode="eval").body, mod, ident, label)
            self._edge(self.app, ident, "contains")
        host = self.config.get("host", {})
        if host.get("id"):
            ident = f"{self.app}:host:{host['id']}"
            self._node(ident, "host", host["id"])
            self._edge(self.app, ident, "contains")
        self._gap(self.app, "host", "NO_HOST_EVIDENCE")

        def unique(items):
            rows = [json.loads(x) for x in sorted({json.dumps(i, sort_keys=True) for i in items})]
            return sorted(rows, key=lambda row: json.dumps({k: v for k, v in row.items() if k != "evidence_ids"}, sort_keys=True))

        files = sorted(self.loader.display(p) for p, mod in self.loader._cache.items()
                       if isinstance(mod, SourceModule))
        # Distinct source witnesses for the same relationship are provenance,
        # not duplicate relationships in the typed graph.
        merged_edges = {}
        for edge in self.edges:
            key = json.dumps({k: v for k, v in edge.items() if k != "evidence_ids"}, sort_keys=True)
            if key not in merged_edges:
                merged_edges[key] = edge
            else:
                merged_edges[key]["evidence_ids"] = sorted(set(merged_edges[key]["evidence_ids"] + edge["evidence_ids"]))
        return {"nodes": sorted(self.nodes.values(), key=lambda x: x["id"]),
                "edges": unique(merged_edges.values()), "facts": unique(self.facts),
                "evidence": sorted(self.evidence.values(), key=lambda x: x["id"]),
                "coverage": unique(self.coverage), "files": files,
                "frameworks": sorted(self.frameworks)}

    def _component(self, node, mod, ident, label, depth=0):
        if depth > MAX_DEPTH:
            self._node(ident, "agent", label, {"resolution": "unknown"})
            self._gap(ident, "framework", "COMPONENT_DEPTH_LIMIT")
            return
        node, mod = self._resolve(node, mod)
        ev = self._ev(mod, node)
        key = (mod.path, id(node))
        if key in self.active:
            self._node(ident, "agent", label, {"resolution": "unknown"}, ev)
            self._gap(ident, "framework", "COMPONENT_CYCLE", ev)
            return
        self.active.add(key)
        try:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                # A factory with a single straight-line return is inspected,
                # not called. Parameters remain unresolved in the local scope.
                returns = [n for n in node.body if isinstance(n, ast.Return)]
                unsupported = any(isinstance(n, (ast.If, ast.For, ast.While, ast.Try, ast.With, ast.AsyncWith)) for n in node.body)
                if len(returns) == 1 and not unsupported:
                    scope = self._function_scope(node, mod)
                    result, result_mod = self._resolve(returns[0].value, scope)
                    if isinstance(result, ast.Call):
                        # Arbitrary factory-side calls can mutate the supplied
                        # construction. Known graph builder calls are handled
                        # by _graph; other side effects require a new pattern.
                        side_effects = [n.value for n in node.body if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)]
                        for effect in side_effects:
                            receiver, receiver_mod = (self._resolve(effect.func.value, scope)
                                                      if isinstance(effect.func, ast.Attribute) else (None, scope))
                            if not (isinstance(receiver, ast.Call) and self._qualified(receiver.func, receiver_mod) in STATE_GRAPHS):
                                self._node(ident, "agent", label, {"resolution": "unknown"}, ev)
                                self._gap(ident, "framework", "FACTORY_SIDE_EFFECTS_NOT_MODELED", ev)
                                return
                        self._component(result, result_mod, ident, label, depth + 1)
                        return
            if isinstance(node, ast.Call):
                qualified = self._qualified(node.func, mod)
                if qualified in CONSTRUCTORS:
                    self._agent(node, mod, ident, label, CONSTRUCTORS[qualified], qualified, depth)
                    return
                if qualified in TOOL_NODES:
                    self.frameworks.add("langgraph")
                    self._node(ident, "agent", label, {"framework": "langgraph", "role": "tool_node"}, ev)
                    kwargs = call_kwargs(node)
                    tools = kwargs.get("tools", node.args[0] if node.args else None)
                    # ToolNode can be preceded by an interrupting graph node
                    # or wrapped by custom tool-call middleware. Its literal
                    # inventory alone does not close the approval path.
                    spread = any(k.arg is None for k in node.keywords) or any(isinstance(a, ast.Starred) for a in node.args)
                    self._tools(tools, mod, ident, {}, False, ev, incomplete=spread)
                    self._gap(ident, "approval", "TOOL_NODE_APPROVAL_PATH_NOT_MODELED", ev)
                    if spread or any(k in kwargs for k in ("wrap_tool_call", "awrap_tool_call")):
                        self._gap(ident, "framework", "TOOL_NODE_EXECUTION_WRAPPER_NOT_MODELED", ev)
                    return
                if isinstance(node.func, ast.Attribute) and node.func.attr == "compile":
                    graph, graph_mod = self._resolve(node.func.value, mod)
                    if isinstance(graph, ast.Call) and self._qualified(graph.func, graph_mod) in STATE_GRAPHS:
                        self._graph(graph, graph_mod, node, ident, label, depth, compile_mod=mod)
                        return
            self._node(ident, "agent", label, {"resolution": "unknown"}, ev)
            self._gap(ident, "framework", "UNSUPPORTED_COMPONENT", ev)
        finally:
            self.active.remove(key)

    def _function_scope(self, function, mod):
        tree = ast.Module(body=function.body, type_ignores=[])
        local = SourceModule.from_tree(tree, display=mod.display, path=mod.path)
        bound_names, imported_names = set(local.symtab), set(local.imports)
        local.symtab = {**mod.symtab, **local.symtab}
        local.imports = {**mod.imports, **local.imports}
        for name in bound_names:
            local.imports.pop(name, None)
        for name in imported_names:
            local.symtab.pop(name, None)
        local.loader = self.loader
        for arg in [*function.args.posonlyargs, *function.args.args, *function.args.kwonlyargs]:
            local.symtab[arg.arg] = ast.Name(id="<parameter>")
            local.imports.pop(arg.arg, None)
        return local

    def _opaque_module_effects(self, mod):
        """Unknown initialization can mutate construction through globals.

        This deliberately does not attempt general interprocedural execution.
        Ordinary definitions, imports and recognized graph builder statements
        remain inspectable; an opaque standalone call closes neither inventory
        nor topology, even when it has no explicit container argument.
        """
        for statement in mod.tree.body:
            if isinstance(statement, (ast.Assign, ast.AnnAssign)):
                for call in ast.walk(statement.value) if statement.value is not None else ():
                    if not isinstance(call, ast.Call):
                        continue
                    target, _ = self._resolve(call.func, mod)
                    if isinstance(target, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        # Assigning the result does not make an opaque local
                        # initializer pure. Comprehensions are included.
                        return True
            if not (isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call)):
                continue
            call = statement.value
            if self._qualified(call.func, mod) in set(CONSTRUCTORS) | GATES | TOOL_NODES:
                continue
            if isinstance(call.func, ast.Attribute):
                receiver, origin = self._resolve(call.func.value, mod)
                if isinstance(receiver, ast.Call) and self._qualified(receiver.func, origin) in STATE_GRAPHS:
                    continue
            return True
        return False

    def _policy(self, expression, mod, details=None):
        # Safe rule configuration is separate from the presence predicate.
        # Human-facing descriptions and arbitrary policy payloads are omitted.
        details = {} if details is None else details
        policy, origin = self._resolve(expression, mod)
        if not isinstance(policy, ast.Dict) or self._mutable(expression, mod):
            return {}, False
        result, complete = {}, True
        for key, value in zip(policy.keys, policy.values):
            if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
                complete = False
                continue
            details.pop(key.value, None)
            resolved, value_mod = self._resolve(value, origin)
            if isinstance(resolved, ast.Constant) and type(resolved.value) is bool:
                result[key.value] = resolved.value
                if resolved.value:
                    details[key.value] = {"configuration": "boolean_default"}
            elif isinstance(resolved, ast.Dict):
                try:
                    literal = ast.literal_eval(resolved)
                except (ValueError, TypeError, SyntaxError):
                    literal = None
                # Conditional decisions cannot prove universal approval.
                allowed = literal.get("allowed_decisions") if isinstance(literal, dict) else None
                if (isinstance(literal, dict) and "when" not in literal and
                        set(literal) <= {"allowed_decisions", "description"} and
                        isinstance(allowed, list) and bool(allowed) and
                        all(type(x) is str and x in {"approve", "edit", "reject", "respond"} for x in allowed)):
                    result[key.value] = True
                    # Decisions are a choice set, not an execution sequence.
                    details[key.value] = {"configuration": "explicit", "allowed_decisions": sorted(set(allowed))}
                else:
                    complete = False
                    result[key.value] = None
            else:
                complete = False
                result[key.value] = None
        return result, complete

    def _agent(self, call, mod, ident, label, framework, qualified, depth):
        self.frameworks.add(framework)
        ev = self._ev(mod, call)
        self._node(ident, "agent", label, {"framework": framework, "constructor": qualified.rsplit(".", 1)[-1]}, ev)
        kwargs = call_kwargs(call)
        if self._opaque_module_effects(mod):
            self._gap(ident, "tools", "OPAQUE_MODULE_INITIALIZATION", ev)
            self._gap(ident, "approval", "OPAQUE_MODULE_INITIALIZATION", ev)
            return
        spread = any(k.arg is None for k in call.keywords) or any(isinstance(a, ast.Starred) for a in call.args)
        policy, policy_complete = {}, not spread
        policy_details = {}
        middleware_complete = True
        approval_evidence = list(ev)
        if "interrupt_on" in kwargs and framework == "deepagents":
            direct_details = {}
            policy, ok = self._policy(kwargs["interrupt_on"], mod, direct_details)
            policy_details = {name: [details] for name, details in direct_details.items()}
            policy_complete &= ok
            policy_node, policy_mod = self._resolve(kwargs["interrupt_on"], mod)
            approval_evidence += self._ev(policy_mod, policy_node)
        elif "interrupt_on" in kwargs:
            policy_complete = False
            self._gap(ident, "approval", "UNSUPPORTED_INTERRUPT_ARGUMENT", ev)
        if "middleware" in kwargs:
            entries, ok = self._sequence(kwargs["middleware"], mod)
            policy_complete &= ok and not self._mutable(kwargs["middleware"], mod)
            middleware_complete &= policy_complete
            for expression, origin in entries:
                middleware, middleware_mod = self._resolve(expression, origin)
                mev = self._ev(middleware_mod, middleware)
                if not isinstance(middleware, ast.Call) or self._qualified(middleware.func, middleware_mod) not in GATES:
                    self._gap(ident, "framework", "UNMODELED_MIDDLEWARE", mev)
                    policy_complete = False
                    middleware_complete = False
                    continue
                kw = call_kwargs(middleware)
                arg = kw.get("interrupt_on", middleware.args[0] if middleware.args else None)
                rule_details = {}
                gates, ok = self._policy(arg, middleware_mod, rule_details)
                if "interrupt_mode" in kw:
                    mode = self._literal(kw["interrupt_mode"], middleware_mod)
                    if not isinstance(mode, str) or mode not in {"batched", "per_call"}:
                        ok = False
                        gates = {name: None for name in gates}
                        rule_details = {}
                        self._gap(ident, "approval", "UNRESOLVED_INTERRUPT_MODE", mev)
                    else:
                        for details in rule_details.values():
                            details["interrupt_mode"] = mode
                policy_node, policy_mod = self._resolve(arg, middleware_mod)
                approval_evidence += mev + self._ev(policy_mod, policy_node)
                policy_complete &= ok and not any(k.arg is None for k in middleware.keywords)
                for name, gate in gates.items():
                    # Several middleware may require approval; unknown must
                    # not overwrite a known positive gate.
                    policy[name] = True if gate is True or policy.get(name) is True else gate
                    if gate is True and name in rule_details:
                        policy_details.setdefault(name, []).append(rule_details[name])
        tools = kwargs.get("tools")
        if tools is None and framework != "deepagents" and len(call.args) > 1:
            tools = call.args[1]
        if framework == "langgraph" and any(k in kwargs for k in ("pre_model_hook", "post_model_hook")):
            policy_complete = False
            self._gap(ident, "framework", "UNMODELED_GRAPH_HOOKS", ev)
        if framework == "deepagents" and any(k in kwargs for k in ("permissions", "profile")):
            policy_complete = False
            self._gap(ident, "approval", "DEEPAGENTS_PROFILE_OR_PERMISSIONS_NOT_EXPANDED", ev)
        if "interrupt_on" in kwargs and framework != "deepagents":
            policy, policy_complete = {}, False
            policy_details = {}
        self._tools(tools, mod, ident, policy, policy_complete, sorted(set(approval_evidence)),
                    incomplete=spread or not middleware_complete, policy_details=policy_details)
        if not policy_complete:
            self._gap(ident, "approval", "UNRESOLVED_APPROVAL_CONFIGURATION", ev)
        else:
            self._cover(ident, "approval", "complete", "LITERAL_APPROVAL_CONFIGURATION", ev)
        if framework == "deepagents":
            self._gap(ident, "framework", "DEEPAGENTS_IMPLICIT_HARNESS_NOT_EXPANDED", ev)
            if "backend" in kwargs:
                self._backend(kwargs["backend"], mod, ident)
            if "subagents" in kwargs:
                self._subagents(kwargs["subagents"], mod, ident, depth + 1)
            else:
                self._gap(ident, "routing", "DEFAULT_SUBAGENT_NOT_RESOLVED", ev)
        if spread:
            self._gap(ident, "framework", "DYNAMIC_CONSTRUCTOR_ARGUMENTS", ev)

    def _tools(self, expression, mod, owner, policy, policy_complete, call_ev, incomplete=False, policy_details=None):
        entries, complete = self._sequence(expression, mod) if expression is not None else ([], True)
        if expression is not None and self._mutable(expression, mod):
            complete = False
            entries = []
        complete &= not incomplete
        names = set()
        for expression, origin in entries:
            function, defining_mod = self._resolve(expression, origin)
            ev = self._ev(defining_mod, function)
            if not isinstance(function, (ast.FunctionDef, ast.AsyncFunctionDef)):
                complete = False
                self._gap(owner, "tools", "UNRESOLVED_TOOL", self._ev(origin, expression))
                continue
            if self._opaque_module_effects(defining_mod):
                complete = False
                self._gap(owner, "tools", "OPAQUE_TOOL_MODULE_INITIALIZATION", ev)
                continue
            info = tool_function_info(function)
            public_name = function.name
            valid_decorators = True
            for decorator in function.decorator_list:
                func = decorator.func if isinstance(decorator, ast.Call) else decorator
                if self._qualified(func, defining_mod) not in TOOL_DECORATORS:
                    valid_decorators = False
                    break
                if isinstance(decorator, ast.Call):
                    kw = call_kwargs(decorator)
                    name_arg = decorator.args[0] if decorator.args else kw.get("name_or_callable")
                    if name_arg is not None:
                        value = self._literal(name_arg, defining_mod)
                        if not isinstance(value, str) or not value:
                            valid_decorators = False
                            break
                        public_name = value
            if not valid_decorators:
                complete = False
                self._gap(owner, "tools", "UNRESOLVED_TOOL_DECORATOR", ev)
                continue
            info.public_name = public_name
            if info.public_name in names:
                complete = False
                self._gap(owner, "tools", "DUPLICATE_PUBLIC_TOOL_NAME", ev)
                continue
            names.add(info.public_name)
            ident = f"{owner}:tool:{info.public_name}"
            operation = resolve_operation(classify_operation(info.public_name, info.docstring))
            substrate, _ = classify_substrate(*info.substrate_hints)
            configured_gate = policy.get(info.public_name)
            gate = True if configured_gate is True else (False if policy_complete else None)
            attrs = {"public_name": info.public_name, "operation": operation.operation, "substrate": substrate}
            if gate is not None:
                attrs["gated"] = gate
            self._node(ident, "tool", info.public_name, attrs, ev)
            self._edge(owner, ident, "registers_tool", call_ev)
            self._fact(owner, "registers_tool", ident, "present", call_ev + ev)
            if operation.confidence != "high":
                self._gap(ident, "effects", "HEURISTIC_OPERATION_REQUIRES_REVIEW", ev)
            if gate is True:
                rule = ident + ":approval"
                configs = (policy_details or {}).get(info.public_name, [])
                configs = sorted(configs, key=lambda row: json.dumps(row, sort_keys=True))
                self._node(rule, "approval_rule", info.public_name, {"action": ident, "rules": configs}, call_ev)
                self._edge(ident, rule, "requires_approval", call_ev)
            self._fact(ident, "requires_approval", ident,
                       "present" if gate is True else "absent" if gate is False else "unknown",
                       call_ev, None if gate is not None else "UNRESOLVED_APPROVAL_CONFIGURATION")
            self._effects(function, defining_mod, ident)
        self._cover(owner, "tools", "complete" if complete else "unknown",
                    "LITERAL_TOOL_INVENTORY" if complete else "UNRESOLVED_TOOL_INVENTORY", call_ev)

    def _effects(self, function, mod, tool_id):
        scope = self._function_scope(function, mod)
        calls, assignments, uncertain = [], [], False

        def supports_method(target, target_mod, method):
            if isinstance(target, ast.List):
                return method in {"append", "extend", "insert", "clear", "pop", "remove"}
            if isinstance(target, ast.Dict):
                return method in {"update", "clear", "pop"}
            if isinstance(target, ast.Set):
                return method in {"add", "update", "clear", "pop", "remove", "discard"}
            return (isinstance(target, ast.Call) and
                    self._qualified(target.func, target_mod) in {"pathlib.Path", "pathlib.PosixPath", "pathlib.WindowsPath"} and
                    method in {"write_text", "write_bytes", "unlink"})

        def inert(expression):
            # Attribute access, subscripting, formatting and operators can
            # dispatch arbitrary Python code. They cannot justify absence.
            if expression is None or isinstance(expression, (ast.Constant, ast.Name)):
                return True
            if isinstance(expression, (ast.List, ast.Tuple)):
                return all(inert(e) for e in expression.elts)
            if isinstance(expression, ast.Dict):
                return all(isinstance(k, ast.Constant) and inert(v)
                           for k, v in zip(expression.keys, expression.values))
            return False

        def walk_body(body):
            nonlocal uncertain
            for statement in body:
                if isinstance(statement, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                    uncertain = True
                    continue
                if isinstance(statement, ast.If):
                    if isinstance(statement.test, ast.Constant):
                        if walk_body(statement.body if statement.test.value else statement.orelse):
                            return True
                    else:
                        uncertain = True
                        then_returns = walk_body(statement.body)
                        else_returns = walk_body(statement.orelse)
                        if then_returns and else_returns:
                            return True
                    continue
                if not isinstance(statement, (ast.Expr, ast.Assign, ast.AnnAssign, ast.Return, ast.Pass)):
                    uncertain = True
                    if not isinstance(statement, (ast.AugAssign, ast.Delete)):
                        continue
                expression = getattr(statement, "value", None)
                if expression is not None and not inert(expression) and not isinstance(expression, ast.Call):
                    uncertain = True
                    if any(isinstance(n, (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp, ast.Lambda))
                           for n in ast.walk(expression)):
                        # A call inside a generator may not execute at all;
                        # iteration/reachability is outside this effect slice.
                        if isinstance(statement, ast.Return):
                            return True
                        continue
                for part in ast.walk(statement):
                    if isinstance(part, (ast.Subscript, ast.Attribute)) and isinstance(part.ctx, (ast.Store, ast.Del)):
                        assignments.append(part)
                        uncertain = True
                calls.extend(n for n in ast.walk(statement) if isinstance(n, ast.Call))
                if isinstance(statement, ast.Return):
                    return True
            return False

        walk_body(function.body)
        known_calls = set()
        for target_id, (target, target_mod) in self.targets.items():
            evidence = []
            for call in calls:
                if not isinstance(call.func, ast.Attribute) or call.func.attr not in WRITES:
                    continue
                receiver, receiver_mod = self._resolve(call.func.value, scope)
                if (target is not None and receiver is target and target_mod is not None and
                        receiver_mod.path == target_mod.path and supports_method(target, target_mod, call.func.attr)):
                    evidence += self._ev(mod, call)
                    known_calls.add(id(call))
            for assignment in assignments:
                receiver, receiver_mod = self._resolve(assignment.value, scope)
                if (target is not None and receiver is target and target_mod is not None and
                        receiver_mod.path == target_mod.path and isinstance(assignment, ast.Subscript) and
                        isinstance(target, (ast.List, ast.Dict))):
                    evidence += self._ev(mod, assignment)
            if evidence:
                # A supported direct write is stronger evidence than a
                # misleading public name such as "read_note".
                self.nodes[tool_id]["attributes"]["operation"] = "W_t"
                self.coverage[:] = [row for row in self.coverage
                                    if not (row["subject"] == tool_id and row["reason"] == "HEURISTIC_OPERATION_REQUIRES_REVIEW")]
                self._edge(tool_id, target_id, "may_write", evidence)
                self._fact(tool_id, "may_write", target_id, "present", evidence)
            else:
                # Any opaque call or unsupported statement can conceal an
                # effect. A no-op literal return is a closed negative scope.
                unknown = uncertain or bool(calls) or target is None
                self._fact(tool_id, "may_write", target_id, "unknown" if unknown else "absent",
                           self._ev(mod, function), "UNRESOLVED_EFFECT" if unknown else "CLOSED_FUNCTION_BODY")
        opaque = uncertain or any(id(call) not in known_calls for call in calls)
        self._cover(tool_id, "effects", "unknown" if opaque else "complete",
                    "UNRESOLVED_CALL_EFFECTS" if opaque else "CONFIGURED_TARGET_EFFECTS_ANALYZED",
                    self._ev(mod, function))

    def _backend(self, expression, mod, owner):
        backend, origin = self._resolve(expression, mod)
        ev = self._ev(origin, backend)
        qualified = self._qualified(backend.func, origin) if isinstance(backend, ast.Call) else None
        if qualified not in BACKENDS:
            self._gap(owner, "framework", "UNRESOLVED_BACKEND", ev)
            return
        ident = owner + ":backend"
        self._node(ident, "backend", BACKENDS[qualified], {"backend_kind": BACKENDS[qualified]}, ev)
        self._edge(owner, ident, "uses_backend", ev)
        self._gap(ident, "effects", "BACKEND_PERMISSIONS_NOT_VERIFIED", ev)

    def _subagents(self, expression, mod, owner, depth):
        entries, complete = self._sequence(expression, mod)
        names = set()
        for entry, entry_mod in entries:
            spec, origin = self._resolve(entry, entry_mod)
            ev = self._ev(origin, spec)
            if not isinstance(spec, ast.Dict) or any(k is None for k in spec.keys):
                complete = False
                self._gap(owner, "routing", "UNRESOLVED_SUBAGENT", ev)
                continue
            values = {k.value: v for k, v in zip(spec.keys, spec.values)
                      if isinstance(k, ast.Constant) and isinstance(k.value, str)}
            name = self._literal(values.get("name"), origin)
            if not isinstance(name, str) or not name or name in names:
                complete = False
                self._gap(owner, "routing", "AMBIGUOUS_SUBAGENT_NAME", ev)
                continue
            names.add(name)
            ident = f"{owner}:{name}"
            if "runnable" in values:
                self._component(values["runnable"], origin, ident, name, depth)
            else:
                self._node(ident, "agent", name, {"framework": "deepagents", "role": "subagent"}, ev)
                details = {}
                policy, policy_complete = self._policy(values["interrupt_on"], origin, details) if "interrupt_on" in values else ({}, False)
                self._tools(values.get("tools"), origin, ident, policy, policy_complete, ev,
                            incomplete="tools" not in values, policy_details={name: [row] for name, row in details.items()})
                if "backend" in values:
                    self._backend(values["backend"], origin, ident)
                self._gap(ident, "framework", "DEEPAGENTS_SUBAGENT_DEFAULTS_NOT_EXPANDED", ev)
            self._edge(owner, ident, "delegates_to", ev)
        self._cover(owner, "routing", "complete" if complete else "unknown",
                    "EXPLICIT_SUBAGENTS_ONLY" if complete else "UNRESOLVED_SUBAGENTS", self._ev(mod, expression))
        # Profile/version-dependent default delegation remains separate.
        self._gap(owner, "routing", "DEFAULT_SUBAGENT_NOT_RESOLVED", self._ev(mod, expression))

    def _graph(self, constructor, mod, compile_call, owner, label, depth, compile_mod=None):
        self.frameworks.add("langgraph")
        ev = self._ev(mod, constructor)
        self._node(owner, "graph", label, {"framework": "langgraph", "constructor": "StateGraph"}, ev)
        if self._opaque_module_effects(mod):
            self._gap(owner, "routing", "OPAQUE_MODULE_INITIALIZATION", ev)
            return
        complete = True
        operations = []
        same_scope = compile_mod is not None and compile_mod.tree is mod.tree
        if same_scope and constructor.lineno > compile_call.lineno:
            self._gap(owner, "routing", "GRAPH_BINDING_REASSIGNED_AFTER_COMPILE", self._ev(mod, constructor))
            return
        for statement in mod.tree.body:
            # Graph mutations inside loops/conditions are deliberately not
            # interpreted as unconditional graph structure.
            candidates = [statement.value] if isinstance(statement, ast.Expr) and isinstance(statement.value, ast.Call) else []
            for call in candidates:
                if isinstance(call.func, ast.Attribute):
                    base, base_mod = self._resolve(call.func.value, mod)
                    if base is constructor and base_mod.path == mod.path:
                        if same_scope and statement.lineno > compile_call.lineno:
                            complete = False
                            self._gap(owner, "routing", "POST_COMPILE_GRAPH_MUTATION", self._ev(mod, call))
                            continue
                        operations.append(call)
            if isinstance(statement, (ast.If, ast.For, ast.While, ast.Try, ast.With)):
                for call in ast.walk(statement):
                    if isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute):
                        base, base_mod = self._resolve(call.func.value, mod)
                        if base is constructor:
                            complete = False
                            self._gap(owner, "routing", "DYNAMIC_GRAPH_MUTATION", self._ev(mod, call))
        nodes = {}
        for call in operations:
            if call.func.attr != "add_node":
                continue
            kw = call_kwargs(call)
            name_expr = call.args[0] if call.args else kw.get("node")
            name = self._literal(name_expr, mod)
            action = call.args[1] if len(call.args) > 1 else kw.get("action")
            cev = self._ev(mod, call)
            if not isinstance(name, str) or not name or action is None or name in nodes:
                complete = False
                self._gap(owner, "routing", "UNRESOLVED_GRAPH_NODE", cev)
                continue
            ident = f"{owner}:node:{name}"
            nodes[name] = ident
            resolved, origin = self._resolve(action, mod)
            if isinstance(resolved, (ast.FunctionDef, ast.AsyncFunctionDef)):
                self._node(ident, "agent", name, {"framework": "langgraph", "role": "opaque_node"}, self._ev(origin, resolved))
                self._gap(ident, "effects", "GRAPH_NODE_BODY_NOT_MODELED", self._ev(origin, resolved))
            else:
                self._component(action, mod, ident, name, depth + 1)
            self._edge(owner, ident, "contains", cev)
            if set(kw) - {"node", "action"}:
                self._gap(ident, "routing", "GRAPH_NODE_OPTIONS_NOT_MODELED", cev)
                complete = False

        def endpoint(expression):
            name = self._literal(expression, mod)
            qualified = self._qualified(expression, mod)
            if qualified in {"langgraph.graph.START", "langgraph.constants.START"}:
                name = "__start__"
            elif qualified in {"langgraph.graph.END", "langgraph.constants.END"}:
                name = "__end__"
            if isinstance(name, str) and name in {"__start__", "__end__"}:
                ident = f"{owner}:{name}"
                self._node(ident, "graph", name, {"role": "boundary"})
                return ident
            return nodes.get(name) if isinstance(name, str) else None

        for call in operations:
            method = call.func.attr
            cev = self._ev(mod, call)
            if method == "add_node":
                continue
            if method in {"add_edge", "set_entry_point", "set_finish_point"}:
                args = list(call.args)
                if method == "set_entry_point":
                    args.insert(0, ast.Constant(value="__start__"))
                if method == "set_finish_point":
                    args.append(ast.Constant(value="__end__"))
                if len(args) != 2:
                    complete = False
                    self._gap(owner, "routing", "UNRESOLVED_GRAPH_EDGE", cev)
                    continue
                source, target = endpoint(args[0]), endpoint(args[1])
                if source and target:
                    self._edge(source, target, "routes_to", cev)
                else:
                    complete = False
                    self._gap(owner, "routing", "UNRESOLVED_GRAPH_EDGE", cev)
            elif method == "add_conditional_edges":
                kwargs = call_kwargs(call)
                source_expr = call.args[0] if call.args else kwargs.get("source")
                mapping = call.args[2] if len(call.args) > 2 else kwargs.get("path_map")
                source = endpoint(source_expr)
                mapping, mapping_mod = self._resolve(mapping, mod)
                if not source or not isinstance(mapping, ast.Dict):
                    complete = False
                    self._gap(owner, "routing", "UNRESOLVED_CONDITIONAL_ROUTES", cev)
                    continue
                for key, value in zip(mapping.keys, mapping.values):
                    condition = self._literal(key, mapping_mod)
                    target = endpoint(value)
                    if type(condition) not in {str, int, bool} or not target:
                        complete = False
                        self._gap(owner, "routing", "UNRESOLVED_CONDITIONAL_ROUTE", cev)
                    else:
                        self._edge(source, target, "routes_to", cev, {"condition": condition, "routing": "conditional"})
                self._gap(owner, "routing", "ROUTE_DECISION_BODY_NOT_MODELED", cev)
            else:
                complete = False
                self._gap(owner, "routing", "UNSUPPORTED_GRAPH_OPERATION", cev)
        if not operations:
            complete = False
        if call_kwargs(compile_call).get("interrupt_before") or call_kwargs(compile_call).get("interrupt_after"):
            self._gap(owner, "approval", "GRAPH_INTERRUPTS_ARE_NOT_TOOL_APPROVAL_PROOF", self._ev(mod, compile_call))
        self._cover(owner, "routing", "complete" if complete else "unknown",
                    "LITERAL_GRAPH_ROUTES" if complete else "PARTIAL_GRAPH_ROUTES", ev)


def build_source_graph(root: Path, config: dict) -> dict:
    """Inspect explicitly configured application entry points under ``root``.

    The normalized config is supplied by :mod:`asm.snapshot.config`. Returned
    files are root-relative inputs, useful for a verified source digest. Host
    observations and deployment inventories are intentionally separate inputs.
    """
    return _Builder(Path(root), config).build()
