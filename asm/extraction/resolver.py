"""
Top-level entry points. Picks the most specific applicable adapter (order
matters: framework-specific adapters are tried before the generic
fallback) and runs it over the parsed source.
"""

from __future__ import annotations

import inspect
import os
from typing import Optional

from asm.extraction.adapters.base import Adapter
from asm.extraction.adapters.deepagents import DeepAgentsAdapter
from asm.extraction.adapters.langchain_generic import LangChainToolAgentAdapter
from asm.extraction.ast_utils import build_symtable, parse
from asm.extraction.references import ModuleLoader, SourceModule
from asm.identity import StructuralIdentity

# Order matters: more specific / harness-aware adapters first.
ADAPTERS: list[Adapter] = [
    DeepAgentsAdapter(),
    LangChainToolAgentAdapter(),
]


def _read_source(path_or_code: str) -> tuple[str, Optional[str]]:
    """Accept either a file path or a raw source string."""
    looks_like_path = (
        "\n" not in path_or_code
        and (path_or_code.endswith(".py") or os.path.exists(path_or_code))
    )
    if looks_like_path and os.path.exists(path_or_code):
        with open(path_or_code, "r", encoding="utf-8") as f:
            return f.read(), path_or_code
    return path_or_code, None


def extract_from_source(
    path_or_code: str,
    declared_only: bool = False,
    adapters: Optional[list[Adapter]] = None,
    root: Optional[str] = None,
) -> StructuralIdentity:
    """Derive a :class:`~asm.identity.StructuralIdentity` from Python
    source (a file path or raw source text). Raises ``ValueError`` if no
    registered adapter recognizes the construction.

    When given a file path, tool references bound by local imports are
    resolved by reading and parsing other files under the project source
    root, never by importing them. ``root`` sets that root explicitly;
    otherwise :func:`~asm.extraction.references.default_root` applies.
    Raw source text is analyzed in single-file mode.
    """

    source, source_name = _read_source(path_or_code)
    tree = parse(source)
    symtab = build_symtable(tree)

    context = SourceModule.from_tree(
        tree,
        display=source_name,
        path=os.path.realpath(source_name) if source_name else None,
    )
    if source_name:
        context.loader = ModuleLoader(source_name, root=root)

    for adapter in adapters or ADAPTERS:
        if adapter.applies(tree, symtab):
            kwargs = {"source_name": source_name, "declared_only": declared_only}
            if _accepts_context(adapter):
                kwargs["context"] = context
            return adapter.extract(tree, symtab, **kwargs)

    raise ValueError(
        "no registered adapter recognized an agent construction in this source. "
        "Known adapters: " + ", ".join(a.name for a in (adapters or ADAPTERS))
    )


def _accepts_context(adapter: Adapter) -> bool:
    try:
        params = inspect.signature(adapter.extract).parameters
    except (TypeError, ValueError):  # pragma: no cover - builtins/callables
        return False
    return "context" in params or any(p.kind is p.VAR_KEYWORD for p in params.values())


def extract(
    path_or_code: str, adapters: Optional[list[Adapter]] = None, root: Optional[str] = None
) -> StructuralIdentity:
    """The *effective* structural identity — resolving harness-supplied
    capabilities the way the resolved deployment closure would (Section
    3.2, Section 6)."""
    return extract_from_source(path_or_code, declared_only=False, adapters=adapters, root=root)


def extract_declared(
    path_or_code: str, adapters: Optional[list[Adapter]] = None, root: Optional[str] = None
) -> StructuralIdentity:
    """The *declared* structural identity — derived only from the
    explicit tool/capability lists a developer wrote, omitting anything
    the harness implicitly supplies. Compare against :func:`extract` with
    :func:`asm.requirements.diff` to reproduce the paper's declared-vs-
    effective drift check (Section 6.4)."""
    return extract_from_source(path_or_code, declared_only=True, adapters=adapters, root=root)
