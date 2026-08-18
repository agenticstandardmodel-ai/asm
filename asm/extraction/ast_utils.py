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
    name: str
    docstring: str = ""
    substrate_hints: list[str] = field(default_factory=list)
    node: ast.AST | None = None


def _decorator_is_tool(dec: ast.AST) -> bool:
    target = dec.func if isinstance(dec, ast.Call) else dec
    if isinstance(target, ast.Name):
        return target.id == "tool"
    if isinstance(target, ast.Attribute):
        return target.attr == "tool"
    return False


def find_tool_functions(tree: ast.Module) -> dict[str, ToolFunctionInfo]:
    """Every function decorated with ``@tool`` (bare or called, plain or
    ``module.tool``), which is the standard LangChain tool-definition
    pattern."""

    out: dict[str, ToolFunctionInfo] = {}
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not any(_decorator_is_tool(d) for d in node.decorator_list):
            continue
        doc = ast.get_docstring(node) or ""
        out[node.name] = ToolFunctionInfo(
            name=node.name,
            docstring=doc,
            substrate_hints=attribute_call_bases(node),
            node=node,
        )
    return out
