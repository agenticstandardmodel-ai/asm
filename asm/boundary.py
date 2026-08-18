"""
Boundary structure (Section 3.6 / Section 4): the points at which
information or control cross a composite's boundary.

Internal composition (:mod:`asm.formula`) describes what a composite
*contains*. Boundary structure describes *where information or control can
enter or leave* that composition — without assigning semantic meaning to
what is carried across the boundary.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class InputBoundary:
    """A direct-invocation input boundary: ``I_k -> X``.

    ``target`` is the element or composite reached by the input (usually
    ``E_s`` for the composite's execution state). ``source`` (``k``) is
    used only when the source or interface class can be resolved from the
    construction — otherwise it defaults to ``"ext"`` for a generic
    external invocation.
    """

    target: str = "E_s"
    source: Optional[str] = "ext"

    def notation(self) -> str:
        label = f"I_{self.source}" if self.source else "I"
        return f"{label}→{self.target}"

    def __str__(self) -> str:
        return self.notation()


@dataclass(frozen=True)
class Delegation:
    """A delegation relationship between two agent composites:
    ``A_i --A_2--> A_j``.

    The result returned through the delegated call is treated as part of
    this relationship unless ``source`` exposes an additional
    communication surface of its own (see Section 3.6).
    """

    source: str
    target: str

    def notation(self) -> str:
        return f"{self.source}─A_2→{self.target}"

    def __str__(self) -> str:
        return self.notation()
