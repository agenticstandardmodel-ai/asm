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
        context=None,
    ) -> StructuralIdentity:
        """Derive a :class:`~asm.identity.StructuralIdentity` from ``tree``.

        When ``declared_only`` is True, the adapter must derive identity
        using *only* the explicitly declared tool/capability lists —
        omitting any capability it would otherwise infer from harness or
        framework documentation. This is what lets callers compare a
        declared identity against the effective one (Section 6.4).

        ``context`` is an optional
        :class:`~asm.extraction.references.SourceModule` for the entry
        file, carrying import bindings and the file's location. Adapters
        that resolve references should use it and record anything they
        recognize but cannot resolve as a diagnostic on the returned
        identity. Adapters written before it existed may omit the
        parameter; the resolver only passes it to adapters that accept it."""
        raise NotImplementedError
