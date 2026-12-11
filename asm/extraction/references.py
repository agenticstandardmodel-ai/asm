"""
Resolve the references a constructor call is given (its tool list and its
approval policy) to definitions, and record every reference that cannot be
resolved as a :class:`~asm.coverage.Diagnostic` instead of dropping it.

Resolution is static. Nothing here imports or executes the target code.
"""

from __future__ import annotations

import ast
import os
from dataclasses import dataclass, field
from typing import Optional, Union

from asm.coverage import UNMODELED, UNRESOLVED, Diagnostic, expr_text
from asm.extraction.ast_utils import (
    SymbolTable,
    ToolFunctionInfo,
    build_symtable,
    literal_value,
    tool_function_info,
)

MAX_DEPTH = 32
# Upper bound on distinct local files parsed for one extraction. Resolution
# reads only what the constructor's references reach, so this is a safety
# valve, not a coverage limit in ordinary projects.
MAX_FILES = 64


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
    # Set on the entry module when the source came from a file, enabling
    # bounded cross-file resolution. ``None`` means single-file mode.
    loader: Optional["ModuleLoader"] = None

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



def default_root(entry_path: str) -> str:
    """The documented default project source root for an entry file.

    Start at the entry file's directory and walk up while the directory is
    a regular package (contains ``__init__.py``). The first directory that
    is not a package is the root. For a script next to its modules this is
    the script's own directory; for ``pkg/agent.py`` inside a package it is
    the directory containing ``pkg``.
    """
    d = os.path.dirname(os.path.abspath(entry_path))
    while os.path.isfile(os.path.join(d, "__init__.py")):
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return d


def _within(path: str, root: str) -> bool:
    try:
        return os.path.commonpath([os.path.realpath(path), root]) == root
    except ValueError:  # different drives on Windows
        return False


class ModuleLoader:
    """Reads and parses local source files under one project root.

    Nothing is imported or executed. Module names map to paths by reading
    the filesystem only (no ``importlib``, no ``find_spec``), resolved
    paths must stay inside the root after following symlinks, and the
    number of files parsed is bounded.
    """

    def __init__(self, entry_path: str, root: Optional[str] = None):
        self.entry_path = os.path.realpath(entry_path)
        self.explicit_root = root is not None
        self.root = os.path.realpath(root if root is not None else default_root(entry_path))
        self.disabled_reason: Optional[str] = None
        if not _within(self.entry_path, self.root):
            self.disabled_reason = f"entry file is outside the project root {self.root}"
        self._cache: dict[str, Union[SourceModule, str]] = {}

    def search_dirs(self) -> list[str]:
        # Absolute imports are looked up in the root and, without an
        # explicit root, also in the entry file's own directory (where
        # Python puts a script's directory on sys.path). A module found
        # in both places at different files is ambiguous.
        dirs = [self.root]
        if not self.explicit_root:
            entry_dir = os.path.dirname(self.entry_path)
            if entry_dir != self.root:
                dirs.append(entry_dir)
        return dirs

    def display(self, path: str) -> str:
        try:
            rel = os.path.relpath(path)
        except ValueError:  # pragma: no cover - different drive on Windows
            return path
        return path if rel.startswith("..") else rel

    def load(self, path: str) -> Union[SourceModule, str]:
        """Parse a local file, or return a reason string if it cannot be."""
        real = os.path.realpath(path)
        if real in self._cache:
            return self._cache[real]
        if not _within(real, self.root):
            return f"{self.display(path)} is outside the project root"
        if len(self._cache) >= MAX_FILES:
            return f"file limit reached ({MAX_FILES} local files)"
        try:
            with open(real, "r", encoding="utf-8") as f:
                tree = ast.parse(f.read(), filename=real)
        except (OSError, UnicodeDecodeError, SyntaxError, ValueError) as exc:
            result: Union[SourceModule, str] = f"could not parse {self.display(path)} ({type(exc).__name__})"
        else:
            result = SourceModule.from_tree(tree, display=self.display(path), path=real)
        self._cache[real] = result
        return result

    @staticmethod
    def _module_file(base: str, parts: list[str]) -> list[str]:
        stem = os.path.join(base, *parts) if parts else base
        found = []
        if parts and os.path.isfile(stem + ".py"):
            found.append(stem + ".py")
        if os.path.isfile(os.path.join(stem, "__init__.py")):
            found.append(os.path.join(stem, "__init__.py"))
        if not found and os.path.isdir(stem):
            found.append(stem)  # namespace package directory
        return found

    def locate(self, binding: ImportBinding, from_path: Optional[str], submodule: Optional[str] = None) -> tuple[str, str]:
        """Locate the module an import names (plus an optional submodule).
        Returns ``("file", path)``, ``("dir", path)`` for a namespace
        package directory, or ``("error", reason)``."""
        parts = binding.module.split(".") if binding.module else []
        if submodule:
            parts = parts + [submodule]
        if binding.level:
            if from_path is None:
                return ("error", "relative import without a file location")
            base = os.path.dirname(from_path)
            for _ in range(binding.level - 1):
                base = os.path.dirname(base)
            if not _within(base, self.root):
                return ("error", "relative import reaches outside the project root")
            candidates = self._module_file(base, parts)
        else:
            candidates = []
            for d in self.search_dirs():
                for c in self._module_file(d, parts):
                    if os.path.realpath(c) not in {os.path.realpath(x) for x in candidates}:
                        candidates.append(c)
        if not candidates:
            name = ("." * binding.level) + ".".join(parts)
            return ("error", f"module {name} not found under the project root")
        files = [c for c in candidates if os.path.isfile(c)]
        if len(files) > 1:
            return ("error", "ambiguous module location: " + ", ".join(self.display(c) for c in files))
        target = files[0] if files else candidates[0]
        if not _within(target, self.root):
            return ("error", f"{self.display(target)} is outside the project root")
        return ("file", target) if files else ("dir", target)


# Lookup results: a definition or other node with the module that holds it,
# a module, or an unresolved reason.
@dataclass
class _Found:
    node: Optional[ast.AST] = None
    module: Optional[SourceModule] = None
    is_module: bool = False
    reason: Optional[str] = None
    via_import: bool = False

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
    # The entry in the constructor's own tool list that led here. Differs
    # from the reference when the tool arrives through an unpacked or
    # imported list.
    call_site_file: Optional[str] = None
    call_site_line: Optional[int] = None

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
            "call_site": _loc(self.call_site_file or self.reference_file, self.call_site_line or self.reference_line),
        }


def _loc(file: Optional[str], line: Optional[int]) -> str:
    where = file or "<source>"
    return f"{where}:{line}" if line is not None else where


class ReferenceResolver:
    """Resolves tool lists and approval policies for one entry module.

    With a :class:`ModuleLoader` on the entry module, names bound by local
    imports are followed into other files under the project root, with
    cycle detection and bounded depth. Without one (raw source text), the
    resolver stays in single-file mode and reports imported names as
    unresolved.
    """

    def __init__(self, entry: SourceModule):
        self.entry = entry
        self.loader = entry.loader

    # ----------------------------------------------------------------- lookup
    def lookup(self, name: str, mod: SourceModule, _seen: Optional[set] = None, _depth: int = 0) -> _Found:
        """Find what ``name`` is bound to in ``mod``, following local
        imports. Never imports or executes anything."""
        seen = _seen if _seen is not None else set()
        key = (mod.path or "<source>", name)
        if key in seen:
            return _Found(reason=f"import cycle while resolving {name}")
        if _depth > MAX_DEPTH:
            return _Found(reason="reference chain is too deep")
        seen.add(key)
        if name in mod.symtab:
            return _Found(node=mod.symtab[name], module=mod)
        binding = mod.imports.get(name)
        if binding is None:
            return _Found(reason=f"no binding for {name} found in {mod.display or '<source>'}")
        found = self._follow(binding, mod, seen, _depth + 1)
        found.via_import = True
        return found

    def _follow(self, binding: ImportBinding, mod: SourceModule, seen: set, depth: int) -> _Found:
        if self.loader is None:
            return _Found(reason=f"imported ({binding.describe()}); cross-file resolution needs a source file path")
        if self.loader.disabled_reason:
            return _Found(reason=f"imported ({binding.describe()}); {self.loader.disabled_reason}")
        located = self.loader.locate(binding, mod.path)
        if located[0] == "error":
            return _Found(reason=f"imported ({binding.describe()}); {located[1]}")
        target_mod = self._load_located(located)
        if isinstance(target_mod, str):
            return _Found(reason=f"imported ({binding.describe()}); {target_mod}")
        if binding.name is None:
            return _Found(module=target_mod, is_module=True)
        if target_mod.path is not None and os.path.isdir(target_mod.path):
            # namespace package: the name can only be a submodule
            return self._submodule(binding, mod, target_mod)
        found = self.lookup(binding.name, target_mod, seen, depth)
        if found.reason and binding.name not in target_mod.symtab and binding.name not in target_mod.imports:
            sub = self._submodule(binding, mod, target_mod)
            if sub.module is not None:
                return sub
        return found

    def _submodule(self, binding: ImportBinding, mod: SourceModule, package: SourceModule) -> _Found:
        located = self.loader.locate(binding, mod.path, submodule=binding.name)
        if located[0] == "error":
            return _Found(reason=f"imported ({binding.describe()}); {located[1]}")
        target = self._load_located(located)
        if isinstance(target, str):
            return _Found(reason=f"imported ({binding.describe()}); {target}")
        return _Found(module=target, is_module=True)

    def _load_located(self, located: tuple[str, str]) -> Union[SourceModule, str]:
        kind, path = located
        if kind == "dir":  # namespace package directory: no source of its own
            return SourceModule(tree=ast.Module(body=[], type_ignores=[]), display=self.loader.display(path), path=path)
        return self.loader.load(path)

    def _attribute(self, node: ast.Attribute, mod: SourceModule) -> _Found:
        """Resolve ``module.name`` where ``module`` is a locally imported module."""
        if not isinstance(node.value, (ast.Name, ast.Attribute)):
            return _Found(reason="attribute of a non-module expression")
        if isinstance(node.value, ast.Name):
            base = self.lookup(node.value.id, mod)
        else:
            base = self._attribute(node.value, mod)
        if base.reason:
            return base
        if not base.is_module:
            return _Found(reason=f"{expr_text(node.value)} is not a local module")
        found = self.lookup(node.attr, base.module)
        found.via_import = True
        return found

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

    def _list(self, node, mod: SourceModule, composite, tools, diags, depth, report_node=None, site=None) -> None:
        # report_node: the node diagnostics point at, e.g. the whole
        # ``*EXTRA`` entry rather than its inner ``EXTRA`` name.
        rn = report_node if report_node is not None else node
        if depth > MAX_DEPTH:
            diags.append(self._diag(composite, "tools", rn, mod, "reference chain is too deep"))
            return
        if isinstance(node, (ast.List, ast.Tuple)):
            for elt in node.elts:
                self._entry(elt, mod, composite, tools, diags, depth + 1, site=site or (mod.display, getattr(elt, 'lineno', None)))
            return
        if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
            # LIST_A + LIST_B: concatenation of literal lists, in order
            self._list(node.left, mod, composite, tools, diags, depth + 1, site=site)
            self._list(node.right, mod, composite, tools, diags, depth + 1, site=site)
            return
        if isinstance(node, (ast.Name, ast.Attribute)):
            found = self.lookup(node.id, mod) if isinstance(node, ast.Name) else self._attribute(node, mod)
            if found.reason:
                diags.append(self._diag(composite, "tools", rn, mod, found.reason))
                return
            if isinstance(found.node, (ast.List, ast.Tuple, ast.BinOp)):
                # Elements resolve in the module that defines the list,
                # since their names are bound there.
                self._list(found.node, found.module, composite, tools, diags, depth + 1, site=site or (mod.display, getattr(node, 'lineno', None)))
                return
            diags.append(self._diag(composite, "tools", rn, mod, "bound to an expression that is not a literal list"))
            return
        diags.append(self._diag(composite, "tools", rn, mod, "tool list is not a literal list or tuple"))

    def _entry(self, elt, mod: SourceModule, composite, tools, diags, depth, site=None) -> None:
        if isinstance(elt, ast.Starred):
            # *LIST expands in place, preserving order. Anything that does
            # not resolve to a literal list is reported by _list.
            self._list(elt.value, mod, composite, tools, diags, depth + 1, report_node=elt, site=site)
            return
        if isinstance(elt, (ast.Name, ast.Attribute)):
            found = self.lookup(elt.id, mod) if isinstance(elt, ast.Name) else self._attribute(elt, mod)
            if found.reason:
                diags.append(self._diag(composite, "tool", elt, mod, found.reason))
                return
            target = found.node
            if isinstance(target, (ast.FunctionDef, ast.AsyncFunctionDef)):
                tools.append(
                    ResolvedTool(
                        info=tool_function_info(target),
                        binding=expr_text(elt),
                        reference_file=mod.display,
                        reference_line=getattr(elt, "lineno", None),
                        definition_file=found.module.display if found.module else mod.display,
                        call_site_file=site[0] if site else None,
                        call_site_line=site[1] if site else None,
                    )
                )
                return
            if found.is_module:
                reason = "names a module, not a tool"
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
        resolved, policy_mod = node, mod
        reason = "approval policy is not a literal mapping"
        if isinstance(node, ast.Name):
            found = self.lookup(node.id, mod)
            resolved, policy_mod = found.node, found.module or mod
            if found.reason:
                reason = found.reason
        if not isinstance(resolved, ast.Dict):
            diags.append(self._diag(composite, "approval-policy", node, mod, reason))
            return set(), diags
        mod = policy_mod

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

    def _policy_value(self, value: ast.AST, mod: SourceModule) -> Optional[bool]:
        if isinstance(value, ast.Name):
            found = self.lookup(value.id, mod)
            if found.node is None:
                return None
            value, mod = found.node, found.module or mod
        if isinstance(value, ast.Constant):
            return bool(value.value)
        if isinstance(value, ast.Dict):
            if any(k is None for k in value.keys):
                return None
            return bool(literal_value(value, mod.symtab))
        return None

    # ---------------------------------------------------------------- helpers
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


def unmodeled(composite: str, subject: str, node: ast.AST, mod: SourceModule, reason: str) -> Diagnostic:
    """A recognized entry whose structural effect ASM does not model."""
    return Diagnostic(
        kind=UNMODELED,
        composite=composite,
        subject=subject,
        expression=expr_text(node),
        reason=reason,
        file=mod.display,
        line=getattr(node, "lineno", None),
    )
