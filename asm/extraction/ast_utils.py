"""
Small, dependency-free AST helpers shared by the framework adapters.

These deliberately do *not* import or execute the target agent framework
(``langchain``, ``deepagents``, ...) — extraction is static, over source
text, so it works even when the framework isn't installed in the
extractor's environment. This mirrors the paper's derivability requirement
(Section 3.2): two observers applying the same rules to the same resolved
construction should get the same answer, and for a statically configured
deployment the construction is the source plus documented framework
behavior (Section 6.1).
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field


SymbolTable = dict[str, ast.AST]


def parse(source: str) -> ast.Module:
    return ast.parse(source)


def build_symtable(tree: ast.Module) -> SymbolTable:
    """Map every top-level ``name = <expr>`` assignment to its RHS node
    (last assignment wins). Only single-target, plain-name assignments are
    tracked — enough to resolve the configuration patterns agent
    frameworks use."""

    table: SymbolTable = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            table[node.targets[0].id] = node.value
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            table[node.name] = node
    return table


def literal_value(node: ast.AST, symtab: SymbolTable, _depth: int = 0):
    """Best-effort resolution of an AST node to a plain Python value.

    * Constants resolve directly.
    * Lists/tuples resolve element-wise; a bare ``Name`` element (e.g. a
      reference to a ``@tool``-decorated function or a sub-agent spec
      variable) resolves to its identifier *string* rather than being
      recursively evaluated, since callers use these to look the
      identifier back up in ``symtab``.
    * Dicts resolve key/value pairs (strings/constants keys expected).
    * A bare ``Name`` at the top level recurses into ``symtab`` once, or
      falls back to the identifier string.
    """

    if _depth > 25:  # pragma: no cover - safety valve against cycles
        return None
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.List, ast.Tuple)):
        out = []
        for elt in node.elts:
            if isinstance(elt, ast.Name):
                out.append(elt.id)
            else:
                out.append(literal_value(elt, symtab, _depth + 1))
        return out
    if isinstance(node, ast.Dict):
        out = {}
        for k, v in zip(node.keys, node.values):
            key = literal_value(k, symtab, _depth + 1) if k is not None else None
            if isinstance(v, ast.Name):
                val = v.id
            else:
                val = literal_value(v, symtab, _depth + 1)
            out[key] = val
        return out
    if isinstance(node, ast.Name):
        if node.id in symtab and _depth == 0:
            return literal_value(symtab[node.id], symtab, _depth + 1)
        return node.id
    return None


def resolve(name_or_node, symtab: SymbolTable):
    """Resolve a bare identifier (string) through the symbol table to its
    defining AST node, or pass an AST node through unchanged."""

    if isinstance(name_or_node, str):
        return symtab.get(name_or_node)
    return name_or_node


def call_name(call: ast.Call) -> str | None:
    """The bare function/attribute name a Call targets, e.g. ``create_deep_agent``
    for both ``create_deep_agent(...)`` and ``deepagents.create_deep_agent(...)``."""

    func = call.func
    if isinstance(func, ast.Name):
        return func.id
    if isinstance(func, ast.Attribute):
        return func.attr
    return None


def call_kwargs(call: ast.Call) -> dict[str, ast.AST]:
    return {kw.arg: kw.value for kw in call.keywords if kw.arg is not None}


def find_calls(tree: ast.AST, name: str) -> list[ast.Call]:
    return [
        n for n in ast.walk(tree)
        if isinstance(n, ast.Call) and call_name(n) == name
    ]


def attribute_call_bases(node: ast.AST) -> list[str]:
    """All base identifiers of attribute-style calls within ``node``,
    e.g. for ``flight_api.search(...)`` this yields ``"flight_api"``. Used
    as a substrate hint — the object a tool body actually talks to."""

    bases = []
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            base = n.func.value
            if isinstance(base, ast.Name):
                bases.append(base.id)
    return bases


@dataclass
class ToolFunctionInfo:
    """A tool definition. ``name`` is the Python function name (the
    binding); ``public_name`` is the tool name the model and approval
    policies see, which differs when the decorator names it explicitly,
    as in ``@tool("save_note")`` on ``def persist_note``."""

    name: str
    docstring: str = ""
    substrate_hints: list[str] = field(default_factory=list)
    node: ast.AST | None = None
    public_name: str = ""
    line: int | None = None

    def __post_init__(self):
        if not self.public_name:
            self.public_name = self.name


def _decorator_is_tool(dec: ast.AST) -> bool:
    target = dec.func if isinstance(dec, ast.Call) else dec
    if isinstance(target, ast.Name):
        return target.id == "tool"
    if isinstance(target, ast.Attribute):
        return target.attr == "tool"
    return False


def _decorator_public_name(dec: ast.AST) -> str | None:
    """The explicit tool name in ``@tool("name")`` or
    ``@tool(name_or_callable="name")``, if written as a string literal."""
    if not isinstance(dec, ast.Call):
        return None
    if dec.args and isinstance(dec.args[0], ast.Constant) and isinstance(dec.args[0].value, str):
        return dec.args[0].value
    for kw in dec.keywords:
        if kw.arg == "name_or_callable" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
            return kw.value.value
    return None


def tool_function_info(node: ast.FunctionDef | ast.AsyncFunctionDef) -> ToolFunctionInfo:
    """Describe a function used as a tool. Works for ``@tool``-decorated
    functions and for plain functions passed directly in a tool list
    (LangChain names those after the function)."""
    public = None
    for dec in node.decorator_list:
        if _decorator_is_tool(dec):
            public = _decorator_public_name(dec)
            break
    return ToolFunctionInfo(
        name=node.name,
        docstring=ast.get_docstring(node) or "",
        substrate_hints=attribute_call_bases(node),
        node=node,
        public_name=public or node.name,
        line=node.lineno,
    )


def is_tool_decorated(node: ast.AST) -> bool:
    return isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and any(
        _decorator_is_tool(d) for d in node.decorator_list
    )


def find_tool_functions(tree: ast.Module) -> dict[str, ToolFunctionInfo]:
    """Every function decorated with ``@tool`` (bare or called, plain or
    ``module.tool``), which is the standard LangChain tool-definition
    pattern. Keyed by Python function name; see
    :attr:`ToolFunctionInfo.public_name` for the tool name."""

    out: dict[str, ToolFunctionInfo] = {}
    for node in ast.walk(tree):
        if is_tool_decorated(node):
            out[node.name] = tool_function_info(node)
    return out
