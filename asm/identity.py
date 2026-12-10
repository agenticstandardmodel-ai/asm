"""
:class:`Composite` (one agent's structural formula + boundary surfaces)
and :class:`StructuralIdentity` (a full resolved deployment closure —
possibly several composites related by delegation).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from asm.formula import Formula
from asm.boundary import InputBoundary, Delegation
from asm.coverage import Diagnostic


@dataclass
class Composite:
    """The structural identity of a single agent composite."""

    name: str
    formula: Formula
    input_boundaries: list[InputBoundary] = field(default_factory=list)
    metadata: dict = field(default_factory=dict)

    def notation(self) -> str:
        return self.formula.notation()

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "formula": self.notation(),
            "elements": sorted(e.symbol for e in self.formula.elements()),
            "input_boundaries": [ib.notation() for ib in self.input_boundaries],
            "metadata": self.metadata,
        }

    def __str__(self) -> str:
        return f"{self.name}: {self.notation()}"


@dataclass
class StructuralIdentity:
    """A resolved deployment closure: one or more composites plus the
    delegation relationships between them.

    ``kind`` distinguishes a *declared* structural identity (the
    architecture recorded for an agent) from an *effective* structural
    identity (the architecture derived from the resolved construction —
    see Section 1 and Section 6.4 of the paper).
    """

    composites: dict[str, Composite] = field(default_factory=dict)
    delegations: list[Delegation] = field(default_factory=list)
    kind: str = "effective"  # "declared" | "effective"
    source: Optional[str] = None  # e.g. a file path, for provenance
    # What the adapter recognized but could not resolve or does not model.
    # Kept apart from the formula: the formula is the observed structure,
    # diagnostics say how much of the construction that structure covers.
    diagnostics: list[Diagnostic] = field(default_factory=list)

    def add(self, composite: Composite) -> "StructuralIdentity":
        self.composites[composite.name] = composite
        return self

    def delegate(self, source: str, target: str) -> "StructuralIdentity":
        self.delegations.append(Delegation(source, target))
        return self

    def note(self, diagnostic: Diagnostic) -> "StructuralIdentity":
        if diagnostic not in self.diagnostics:
            self.diagnostics.append(diagnostic)
        return self

    @property
    def complete(self) -> bool:
        """True when the adapter resolved every reference it recognized.
        An incomplete identity's formula covers the analyzed portion only."""
        return not self.diagnostics

    def diagnostics_for(self, composite: str) -> list[Diagnostic]:
        return [d for d in self.diagnostics if d.composite == composite]

    def __getitem__(self, name: str) -> Composite:
        return self.composites[name]

    def __iter__(self):
        return iter(self.composites.values())

    def __len__(self) -> int:
        return len(self.composites)

    def root_composites(self) -> list[Composite]:
        """Composites that are not the target of any delegation — i.e.
        entry points reachable directly from outside the deployment."""
        targets = {d.target for d in self.delegations}
        return [c for c in self.composites.values() if c.name not in targets]

    def to_dict(self) -> dict:
        return {
            "kind": self.kind,
            "source": self.source,
            "composites": {n: c.to_dict() for n, c in self.composites.items()},
            "delegations": [d.notation() for d in self.delegations],
            "coverage": {
                "complete": self.complete,
                "diagnostics": [d.to_dict() for d in self.diagnostics],
            },
        }

    def summary(self) -> str:
        lines = [f"StructuralIdentity ({self.kind})" + (f" — {self.source}" if self.source else "")]
        for c in self.composites.values():
            lines.append(f"  {c}")
            for ib in c.input_boundaries:
                lines.append(f"    {ib.notation()}")
        for d in self.delegations:
            lines.append(f"  {d.notation()}")
        return "\n".join(lines)

    def __str__(self) -> str:
        return self.summary()
