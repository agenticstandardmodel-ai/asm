"""The intermediate representation extractors build before assembling a
:class:`~asm.identity.Composite`: one row per reachable capability, mirroring
Table 4 (the capability-to-element derivation table) in the paper."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class Capability:
    """One reachable capability: a named tool or harness-supplied function,
    classified to an operation/substrate element pair (or, for workflow
    state and delegation, a bare element / relationship)."""

    tool_name: str
    agent: str
    operation: Optional[str]  # element symbol, e.g. "R_t"; None for pure-state capabilities
    substrate: Optional[str] = None  # element symbol, e.g. "E_x"
    gated: bool = False
    contained: Optional[str] = None  # containment scope name, e.g. "sandbox"
    origin: str = "declared"  # "declared" | "harness"
    note: str = ""
    # How far the classifier can be trusted for this row: "high" | "low" |
    # "none". Anything other than "high" means the operation element was
    # inferred under ambiguity or under the fail-safe policy and should be
    # confirmed by a human before the identity is relied on.
    confidence: str = "high"
    reason: str = ""

    @property
    def needs_review(self) -> bool:
        """True when this row's operation element was not confidently derived."""
        return self.operation is not None and self.confidence != "high"

    def __str__(self) -> str:  # pragma: no cover - debug helper
        op = f"{self.operation}+{self.substrate}" if self.substrate else self.operation
        flags = []
        if self.gated:
            flags.append("gated")
        if self.contained:
            flags.append(f"in:{self.contained}")
        if self.needs_review:
            flags.append(f"confidence:{self.confidence}")
        flag_s = f" [{', '.join(flags)}]" if flags else ""
        return f"{self.tool_name} ({self.agent}): {op}{flag_s} <{self.origin}>"
