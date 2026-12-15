"""
Governance requirements evaluated *against* a derived structural identity
(Section 6): "The formula describes the architecture that is
present, while the requirement describes a condition imposed on that
architecture." Requirements are deliberately kept separate from the
structural formula itself.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from asm.coverage import Diagnostic
from asm.identity import StructuralIdentity, Composite


@dataclass(frozen=True)
class RequirementResult:
    requirement: str
    composite: str
    satisfied: bool
    detail: str = ""
    # True when the composite's identity has unresolved or unmodeled
    # structure: a PASS then holds for the analyzed portion only, since a
    # missing tool or middleware cannot fail a check it is absent from.
    incomplete: bool = False

    def __str__(self) -> str:
        status = "PASS" if self.satisfied else "FAIL"
        suffix = " (analysis incomplete; result covers the analyzed portion only)" if self.incomplete else ""
        return f"[{status}] {self.composite}: {self.requirement} — {self.detail}{suffix}"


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
        from asm.formula import Coupling, Gated, Motifs, Bond, Containment

        offenders = []

        def walk(node):
            if isinstance(node, Coupling):
                if node.operation == self.operation and (
                    self.substrate is None or node.substrate == self.substrate
                ):
                    offenders.append(node.notation())
            elif isinstance(node, (Gated, Motifs)):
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
        from asm.formula import Coupling, Gated, Motifs, Bond, Containment

        offenders = []
        unknowns = []

        def walk(node, gated=None):
            if isinstance(node, Gated):
                walk(node.child, gated=True)
            elif isinstance(node, Motifs):
                if node.gating is not None:
                    gated = node.gating == "gated"
                walk(node.child, gated=gated)
            elif isinstance(node, Coupling):
                if node.operation == self.operation and (
                    self.substrate is None or node.substrate == self.substrate
                ):
                    if gated is False:
                        offenders.append(node.notation())
                    elif gated is None:
                        unknowns.append(node.notation())
            elif isinstance(node, Containment):
                for c in node.children:
                    walk(c, gated=gated)
            elif isinstance(node, Bond):
                walk(node.parent, gated=gated)
                for c in node.children:
                    walk(c, gated=gated)

        walk(composite.formula.root)
        satisfied = not offenders and not unknowns
        details = []
        if offenders:
            details.append(f"ungated: {', '.join(offenders)}")
        if unknowns:
            details.append(f"gate unexamined: {', '.join(unknowns)}")
        detail = "; ".join(details) if details else "all gated"
        return RequirementResult(f"{self.operation} gated", composite.name, satisfied,
                                 detail, incomplete=bool(unknowns))


def evaluate_all(identity: StructuralIdentity, requirements: list[Requirement]) -> list[RequirementResult]:
    from dataclasses import replace

    results = []
    for composite in identity:
        incomplete = bool(identity.diagnostics_for(composite.name))
        for req in requirements:
            r = req.evaluate(composite)
            results.append(replace(r, incomplete=True) if incomplete else r)
    return results


# ---------------------------------------------------------------------------
# Declared vs. effective diff (Section 6.4 — structural drift)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DriftReport:
    composite: str
    added_elements: list[str]
    removed_elements: list[str]
    declared_formula: str
    effective_formula: str
    # Unresolved or unmodeled structure behind either formula. Kept apart
    # from the observed change: a report can carry real drift and
    # incomplete coverage at the same time.
    diagnostics: list[Diagnostic] = field(default_factory=list)

    @property
    def drifted(self) -> bool:
        return bool(self.added_elements or self.removed_elements) or (
            self.declared_formula != self.effective_formula
        )

    @property
    def complete(self) -> bool:
        return not self.diagnostics

    def to_dict(self) -> dict:
        return {
            "composite": self.composite,
            "drifted": self.drifted,
            "complete": self.complete,
            "added_elements": list(self.added_elements),
            "removed_elements": list(self.removed_elements),
            "declared_formula": self.declared_formula,
            "effective_formula": self.effective_formula,
            "diagnostics": [d.to_dict() for d in self.diagnostics],
        }

    def __str__(self) -> str:
        n = len(self.diagnostics)
        coverage = f"analysis incomplete, {n} unresolved or unmodeled reference{'s' if n != 1 else ''}"
        if not self.drifted:
            if self.complete:
                return f"{self.composite}: no drift"
            return f"{self.composite}: no drift found in the analyzed portion ({coverage})"
        parts = [f"{self.composite}: DRIFT DETECTED"]
        if self.added_elements:
            parts.append(f"  + added:   {', '.join(self.added_elements)}")
        if self.removed_elements:
            parts.append(f"  - removed: {', '.join(self.removed_elements)}")
        parts.append(f"  declared:  {self.declared_formula}")
        parts.append(f"  effective: {self.effective_formula}")
        if not self.complete:
            parts.append(f"  coverage:  {coverage}")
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
                diagnostics=_merge(declared.diagnostics_for(name), effective.diagnostics_for(name)),
            )
        )
    return reports


def _merge(a: list[Diagnostic], b: list[Diagnostic]) -> list[Diagnostic]:
    """Union of two diagnostic lists, keeping first-seen order. The same
    unresolved reference usually appears in both views."""
    out: list[Diagnostic] = []
    for d in a + b:
        if d not in out:
            out.append(d)
    return out


def coverage_gaps(declared: StructuralIdentity, effective: StructuralIdentity) -> list[Diagnostic]:
    """Diagnostics from either identity that belong to no composite in the
    comparison (for example an adapter-level gap)."""
    names = set(declared.composites) | set(effective.composites)
    return [d for d in _merge(declared.diagnostics, effective.diagnostics) if d.composite not in names]
