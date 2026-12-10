"""Coverage diagnostics: what an adapter recognized but could not resolve.

A structural formula only represents what the adapter resolved. When a
constructor is recognized but part of its configuration is not (a tool
reference ASM cannot trace to a definition, a ``**kwargs`` spread, a
middleware entry ASM does not model), that gap is recorded here instead of
being dropped. Callers then see two separate facts: the observed structure,
and whether that structure covers everything the constructor was given.

Two kinds are distinguished:

* ``unresolved``: a reference that should contribute structure (a tool, a
  tool list, an approval policy, a sub-agent spec) but could not be traced.
* ``unmodeled``: a recognized entry whose structural effect ASM does not
  model (for example custom middleware), so the effective view may be
  missing capability or gates it supplies.

Either kind makes an identity *incomplete*. Neither changes the formula.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass
from typing import Optional

UNRESOLVED = "unresolved"
UNMODELED = "unmodeled"


@dataclass(frozen=True)
class Diagnostic:
    kind: str  # UNRESOLVED | UNMODELED
    composite: str
    subject: str  # "tool" | "tools" | "approval-policy" | "middleware" | "subagent"
    expression: str
    reason: str
    file: Optional[str] = None
    line: Optional[int] = None

    @property
    def location(self) -> str:
        where = self.file or "<source>"
        return f"{where}:{self.line}" if self.line is not None else where

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "composite": self.composite,
            "subject": self.subject,
            "expression": self.expression,
            "reason": self.reason,
            "file": self.file,
            "line": self.line,
        }

    def __str__(self) -> str:
        return f"{self.composite}: {self.kind} {self.subject} {self.expression} at {self.location} ({self.reason})"


def expr_text(node: ast.AST) -> str:
    """Short source text for a node, for diagnostics."""
    try:
        text = ast.unparse(node)
    except Exception:  # pragma: no cover - defensive
        text = type(node).__name__
    return text if len(text) <= 80 else text[:77] + "..."
