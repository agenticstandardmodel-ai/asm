"""Shared helpers for assembling a :class:`~asm.identity.Composite` from a
list of derived :class:`~asm.extraction.capability.Capability` rows, in the
order the paper's worked examples use: cognition/retention/state core,
then any containment scope, then declared operation couplings, then an
outward response channel last."""

from __future__ import annotations

from typing import Optional

from asm.boundary import InputBoundary
from asm.formula import Bond, Coupling, Containment, Formula, Gated, Leaf
from asm.identity import Composite
from asm.extraction.capability import Capability


def build_composite(
    name: str,
    *,
    include_gc: bool = True,
    include_wm: bool = True,
    workflow_state: bool = False,
    sandbox_couplings: Optional[list[tuple[str, str]]] = None,
    loose_harness_couplings: Optional[list[tuple[str, str]]] = None,
    capabilities: Optional[list[Capability]] = None,
    response_channel: bool = False,
    input_boundary: bool = False,
    metadata: Optional[dict] = None,
) -> Composite:
    children = []
    if include_gc:
        children.append(Leaf("G_c"))
    if include_wm:
        children.append(Leaf("W_m"))
    if workflow_state:
        children.append(Leaf("W_s"))
    if sandbox_couplings:
        children.append(
            Containment(tuple(Coupling(op, sub) for op, sub in sandbox_couplings), scope="sandbox")
        )
    if loose_harness_couplings:
        for op, sub in loose_harness_couplings:
            children.append(Coupling(op, sub))
    review: list[dict] = []
    for cap in capabilities or []:
        if cap.operation is None:
            # Pure-state / relationship rows (workflow state, delegation) carry
            # no operation element by design and are assembled by the adapter
            # directly. An *unclassified* tool must never reach here — adapters
            # route classifications through classify.resolve_operation(), which
            # applies the fail-safe operation — because dropping it silently
            # would understate the capability the deployment makes reachable.
            continue
        node: object = Coupling(cap.operation, cap.substrate or "E_x")
        if cap.gated:
            node = Gated(node)
        children.append(node)
        if cap.needs_review:
            review.append(
                {
                    "tool": cap.tool_name,
                    "element": f"{cap.operation}+{cap.substrate or 'E_x'}",
                    "confidence": cap.confidence,
                    "reason": cap.reason,
                }
            )
    if response_channel:
        children.append(Coupling("C_t", "E_x"))

    root = Bond(Leaf("E_s"), tuple(children))
    formula = Formula(root)
    meta = dict(metadata or {})
    if review:
        meta["review"] = review
    return Composite(
        name=name,
        formula=formula,
        input_boundaries=[InputBoundary()] if input_boundary else [],
        metadata=meta,
    )
