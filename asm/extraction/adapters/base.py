"""Adapter interface. Extraction is deliberately framework-pluggable: any
LangChain-family (or other) agent implementation gets structural identity
by way of an :class:`Adapter` that recognizes its construction pattern in
source and knows which capabilities its harness implicitly supplies."""

from __future__ import annotations

import ast
from typing import Optional

from asm.extraction.ast_utils import SymbolTable
from asm.identity import StructuralIdentity


class Adapter:
    """Base class for a framework-specific structural-identity extractor."""

    name: str = "base"

    def applies(self, tree: ast.Module, symtab: SymbolTable) -> bool:
        """Return True if this adapter recognizes a construction pattern
        in ``tree`` it knows how to derive structural identity from."""
        raise NotImplementedError

    def extract(
        self,
        tree: ast.Module,
        symtab: SymbolTable,
        source_name: Optional[str] = None,
        declared_only: bool = False,
    ) -> StructuralIdentity:
        """Derive a :class:`~asm.identity.StructuralIdentity` from ``tree``.

        When ``declared_only`` is True, the adapter must derive identity
        using *only* the explicitly declared tool/capability lists —
        omitting any capability it would otherwise infer from harness or
        framework documentation. This is what lets callers compare a
        declared identity against the effective one (Section 5.6)."""
        raise NotImplementedError
