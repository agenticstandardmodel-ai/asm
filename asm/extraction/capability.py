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

    def __str__(self) -> str:  # pragma: no cover - debug helper
        op = f"{self.operation}+{self.substrate}" if self.substrate else self.operation
        flags = []
        if self.gated:
            flags.append("gated")
        if self.contained:
            flags.append(f"in:{self.contained}")
        flag_s = f" [{', '.join(flags)}]" if flags else ""
        return f"{self.tool_name} ({self.agent}): {op}{flag_s} <{self.origin}>"
