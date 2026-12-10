"""
Resolve the references a constructor call is given (its tool list and its
approval policy) to definitions, and record every reference that cannot be
resolved as a :class:`~asm.coverage.Diagnostic` instead of dropping it.

Resolution is static. Nothing here imports or executes the target code.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import Optional

from asm.coverage import UNRESOLVED, Diagnostic, expr_text
from asm.extraction.ast_utils import (
    SymbolTable,
    ToolFunctionInfo,
    build_symtable,
    literal_value,
    tool_function_info,
)

MAX_DEPTH = 32


@dataclass(frozen=True)
class ImportBinding:
    """A top-level ``import``/``from ... import`` binding of a local name."""

    module: Optional[str]  # dotted module name as written, None for "from . import x"
    level: int  # 0 for absolute imports, N for N leading dots
    name: Optional[str]  # imported attribute for "from m import name", None for "import m"
    line: int

    def describe(self) -> str:
        dots = "." * self.level
        mod = f"{dots}{self.module or ''}"
        return f"from {mod} import {self.name}" if self.name else f"import {mod}"


@dataclass
class SourceModule:
    """One parsed source file plus the name bindings resolution needs."""

    tree: ast.Module
    display: Optional[str] = None  # name used in diagnostics and locations
    path: Optional[str] = None  # real path on disk, None for raw source text
    symtab: SymbolTable = field(default_factory=dict)
    imports: dict[str, ImportBinding] = field(default_factory=dict)

    @classmethod
    def from_tree(cls, tree: ast.Module, display: Optional[str] = None, path: Optional[str] = None) -> "SourceModule":
        symtab = build_symtable(tree)
        imports: dict[str, ImportBinding] = {}
        # Walk top-level statements in order so a later assignment shadows
        # an earlier import of the same name and vice versa.
        for node in tree.body:
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.asname:
                        imports[alias.asname] = ImportBinding(alias.name, 0, None, node.lineno)
                    else:
                        top = alias.name.split(".")[0]
                        imports[top] = ImportBinding(top, 0, None, node.lineno)
            elif isinstance(node, ast.ImportFrom):
                for alias in node.names:
                    if alias.name == "*":
                        continue
                    local = alias.asname or alias.name
                    imports[local] = ImportBinding(node.module, node.level, alias.name, node.lineno)
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        imports.pop(target.id, None)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                imports.pop(node.name, None)
        for name in imports:
            symtab.pop(name, None)
        return cls(tree=tree, display=display, path=path, symtab=symtab, imports=imports)


@dataclass
class ResolvedTool:
    """A tool reference traced to its definition.

    The Python binding at the call site, the definition, and the public
    tool name are kept apart, so an alias or a file move changes only
    locations, never the public name the formula and policies key on.
    """

    info: ToolFunctionInfo
    binding: str
    reference_file: Optional[str]
    reference_line: Optional[int]
    definition_file: Optional[str]

    @property
    def public_name(self) -> str:
        return self.info.public_name

    def to_dict(self) -> dict:
        return {
            "name": self.public_name,
            "binding": self.binding,
            "function": self.info.name,
            "definition": _loc(self.definition_file, self.info.line),
            "reference": _loc(self.reference_file, self.reference_line),
        }


def _loc(file: Optional[str], line: Optional[int]) -> str:
    where = file or "<source>"
    return f"{where}:{line}" if line is not None else where


class ReferenceResolver:
    """Resolves tool lists and approval policies for one entry module."""

    def __init__(self, entry: SourceModule):
        self.entry = entry

    # ------------------------------------------------------------------ tools
    def tool_list(
        self, node: Optional[ast.AST], composite: str
    ) -> tuple[list[ResolvedTool], list[Diagnostic]]:
        """Resolve a ``tools=`` argument. ``None`` (argument absent) and an
        empty literal both mean a known empty inventory."""
        tools: list[ResolvedTool] = []
        diags: list[Diagnostic] = []
        if node is not None:
            self._list(node, self.entry, composite, tools, diags, 0)
        return tools, diags

    def _list(self, node, mod: SourceModule, composite, tools, diags, depth) -> None:
        if depth > MAX_DEPTH:
            diags.append(self._diag(composite, "tools", node, mod, "reference chain is too deep"))
            return
        if isinstance(node, (ast.List, ast.Tuple)):
            for elt in node.elts:
                self._entry(elt, mod, composite, tools, diags, depth + 1)
            return
        if isinstance(node, ast.Name):
            target = mod.symtab.get(node.id)
            if isinstance(target, (ast.List, ast.Tuple)):
                self._list(target, mod, composite, tools, diags, depth + 1)
                return
            if node.id in mod.imports:
                diags.append(self._import_diag(composite, "tools", node, mod))
                return
            reason = "no binding found" if target is None else "bound to an expression that is not a literal list"
            diags.append(self._diag(composite, "tools", node, mod, reason))
            return
        diags.append(self._diag(composite, "tools", node, mod, "tool list is not a literal list or tuple"))

    def _entry(self, elt, mod: SourceModule, composite, tools, diags, depth) -> None:
        if isinstance(elt, ast.Starred):
            diags.append(self._diag(composite, "tool", elt, mod, "unpacked expression is not expanded"))
            return
        if isinstance(elt, ast.Name):
            target = mod.symtab.get(elt.id)
            if isinstance(target, (ast.FunctionDef, ast.AsyncFunctionDef)):
                tools.append(
                    ResolvedTool(
                        info=tool_function_info(target),
                        binding=elt.id,
                        reference_file=mod.display,
                        reference_line=getattr(elt, "lineno", None),
                        definition_file=mod.display,
                    )
                )
                return
            if elt.id in mod.imports:
                diags.append(self._import_diag(composite, "tool", elt, mod))
                return
            if target is None:
                reason = "no binding found"
            elif isinstance(target, ast.Call):
                reason = "tool is built by a call expression (factory or class instance)"
            else:
                reason = "bound to an expression that is not a tool definition"
            diags.append(self._diag(composite, "tool", elt, mod, reason))
            return
        if isinstance(elt, ast.Call):
            diags.append(self._diag(composite, "tool", elt, mod, "tool is built by a call expression (factory or class instance)"))
            return
        diags.append(self._diag(composite, "tool", elt, mod, "unsupported tool expression"))

    # --------------------------------------------------------------- policies
    def approval_policy(
        self, node: ast.AST, composite: str
    ) -> tuple[set[str], list[Diagnostic]]:
        """Tool names gated by an ``interrupt_on`` mapping.

        Only literal values count. ``True`` or a non-empty literal config
        dict gates; ``False``, ``None`` and an empty dict do not. A value
        ASM cannot resolve, or one that is conditional, is reported and not
        treated as a gate: an unresolved policy is never represented as an
        unconditional gate.
        """
        mod = self.entry
        diags: list[Diagnostic] = []
        resolved = node
        if isinstance(node, ast.Name):
            resolved = mod.symtab.get(node.id)
        if not isinstance(resolved, ast.Dict):
            reason = "approval policy is not a literal mapping"
            if isinstance(node, ast.Name) and node.id in mod.imports:
                reason = f"approval policy is imported ({mod.imports[node.id].describe()})"
            diags.append(self._diag(composite, "approval-policy", node, mod, reason))
            return set(), diags

        gated: set[str] = set()
        for key, value in zip(resolved.keys, resolved.values):
            if key is None:
                diags.append(self._diag(composite, "approval-policy", value, mod, "mapping spread (**) is not expanded"))
                continue
            if not (isinstance(key, ast.Constant) and isinstance(key.value, str)):
                diags.append(self._diag(composite, "approval-policy", key, mod, "policy key is not a string literal"))
                continue
            decided = self._policy_value(value, mod)
            if decided is None:
                diags.append(
                    self._diag(
                        composite,
                        "approval-policy",
                        value,
                        mod,
                        f"policy for {key.value!r} is not a literal value (dynamic or conditional)",
                    )
                )
                continue
            if decided:
                gated.add(key.value)
        return gated, diags

    @staticmethod
    def _policy_value(value: ast.AST, mod: SourceModule) -> Optional[bool]:
        if isinstance(value, ast.Name):
            value = mod.symtab.get(value.id)
            if value is None:
                return None
        if isinstance(value, ast.Constant):
            return bool(value.value)
        if isinstance(value, ast.Dict):
            if any(k is None for k in value.keys):
                return None
            return bool(literal_value(value, mod.symtab))
        return None

    # ---------------------------------------------------------------- helpers
    def _import_diag(self, composite, subject, node, mod: SourceModule) -> Diagnostic:
        binding = mod.imports[node.id]
        return self._diag(
            composite,
            subject,
            node,
            mod,
            f"imported ({binding.describe()}); cross-file resolution is not available",
        )

    @staticmethod
    def _diag(composite, subject, node, mod: SourceModule, reason) -> Diagnostic:
        return Diagnostic(
            kind=UNRESOLVED,
            composite=composite,
            subject=subject,
            expression=expr_text(node) if node is not None else "",
            reason=reason,
            file=mod.display,
            line=getattr(node, "lineno", None),
        )
