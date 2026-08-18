"""
Governance requirements evaluated *against* a derived structural identity
(Section 5.6 / Section 6): "The formula describes the architecture that is
present, while the requirement describes a condition imposed on that
architecture." Requirements are deliberately kept separate from the
structural formula itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from asm.identity import StructuralIdentity, Composite


@dataclass(frozen=True)
class RequirementResult:
    requirement: str
    composite: str
    satisfied: bool
    detail: str = ""

    def __str__(self) -> str:
        status = "PASS" if self.satisfied else "FAIL"
        return f"[{status}] {self.composite}: {self.requirement} — {self.detail}"


class Requirement:
    """Base class for a structural requirement."""

    name: str = "requirement"

    def evaluate(self, composite: Composite) -> RequirementResult:  # pragma: no cover - interface
        raise NotImplementedError


@dataclass
class NoCoupling(Requirement):
    """No coupling using ``operation`` is present anywhere in the composite
    (optionally restricted to a specific ``substrate``)."""

    operation: str
    substrate: Optional[str] = None
    name: str = "no-coupling"

    def evaluate(self, composite: Composite) -> RequirementResult:
        from asm.formula import Coupling, Gated, Bond, Containment

        offenders = []

        def walk(node):
            if isinstance(node, Coupling):
                if node.operation == self.operation and (
                    self.substrate is None or node.substrate == self.substrate
                ):
                    offenders.append(node.notation())
            elif isinstance(node, Gated):
                walk(node.child)
            elif isinstance(node, Containment):
                for c in node.children:
                    walk(c)
            elif isinstance(node, Bond):
                walk(node.parent)
                for c in node.children:
                    walk(c)

        walk(composite.formula.root)
        satisfied = not offenders
        target = f"{self.operation}+{self.substrate}" if self.substrate else self.operation
        detail = "absent" if satisfied else f"present: {', '.join(offenders)}"
        return RequirementResult(f"no {target} coupling", composite.name, satisfied, detail)


@dataclass
class Contained(Requirement):
    """Every coupling using ``operation`` must resolve inside a containment
    scope (e.g. code execution must be sandboxed)."""

    operation: str
    scope: Optional[str] = None
    name: str = "contained"

    def evaluate(self, composite: Composite) -> RequirementResult:
        from asm.graph import StructuralGraph
        from asm.identity import StructuralIdentity as _SI

        si = _SI(kind="check")
        si.add(composite)
        sg = StructuralGraph.from_identity(si)
        offenders = [
            n
            for n, d in sg.g.nodes(data=True)
            if d.get("symbol") == self.operation
            and d.get("kind") == "coupling"
            and not (d.get("contained_in") and (self.scope is None or d["contained_in"] == self.scope))
        ]
        satisfied = not offenders
        detail = "contained" if satisfied else f"uncontained: {offenders}"
        return RequirementResult(f"{self.operation} contained", composite.name, satisfied, detail)


@dataclass
class Gate(Requirement):
    """Every coupling using ``operation`` (optionally against ``substrate``)
    must be gated."""

    operation: str
    substrate: Optional[str] = None
    name: str = "gated"

    def evaluate(self, composite: Composite) -> RequirementResult:
        from asm.formula import Coupling, Gated, Bond, Containment

        offenders = []

        def walk(node, gated=False):
            if isinstance(node, Gated):
                walk(node.child, gated=True)
            elif isinstance(node, Coupling):
                if node.operation == self.operation and (
                    self.substrate is None or node.substrate == self.substrate
                ):
                    if not gated:
                        offenders.append(node.notation())
            elif isinstance(node, Containment):
                for c in node.children:
                    walk(c)
            elif isinstance(node, Bond):
                walk(node.parent)
                for c in node.children:
                    walk(c)

        walk(composite.formula.root)
        satisfied = not offenders
        detail = "all gated" if satisfied else f"ungated: {', '.join(offenders)}"
        return RequirementResult(f"{self.operation} gated", composite.name, satisfied, detail)


def evaluate_all(identity: StructuralIdentity, requirements: list[Requirement]) -> list[RequirementResult]:
    results = []
    for composite in identity:
        for req in requirements:
            results.append(req.evaluate(composite))
    return results


# ---------------------------------------------------------------------------
# Declared vs. effective diff (Section 5.6 — structural drift)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DriftReport:
    composite: str
    added_elements: list[str]
    removed_elements: list[str]
    declared_formula: str
    effective_formula: str

    @property
    def drifted(self) -> bool:
        return bool(self.added_elements or self.removed_elements) or (
            self.declared_formula != self.effective_formula
        )

    def __str__(self) -> str:
        if not self.drifted:
            return f"{self.composite}: no drift"
        parts = [f"{self.composite}: DRIFT DETECTED"]
        if self.added_elements:
            parts.append(f"  + added:   {', '.join(self.added_elements)}")
        if self.removed_elements:
            parts.append(f"  - removed: {', '.join(self.removed_elements)}")
        parts.append(f"  declared:  {self.declared_formula}")
        parts.append(f"  effective: {self.effective_formula}")
        return "\n".join(parts)


def diff(declared: StructuralIdentity, effective: StructuralIdentity) -> list[DriftReport]:
    """Compare a declared baseline against an effective (resolved) identity,
    composite by composite."""

    reports = []
    names = set(declared.composites) | set(effective.composites)
    for name in sorted(names):
        d = declared.composites.get(name)
        e = effective.composites.get(name)
        d_symbols = {el.symbol for el in d.formula.elements()} if d else set()
        e_symbols = {el.symbol for el in e.formula.elements()} if e else set()
        reports.append(
            DriftReport(
                composite=name,
                added_elements=sorted(e_symbols - d_symbols),
                removed_elements=sorted(d_symbols - e_symbols),
                declared_formula=d.notation() if d else "(absent)",
                effective_formula=e.notation() if e else "(absent)",
            )
        )
    return reports
