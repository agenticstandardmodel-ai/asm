"""
The candidate element inventory (Section 3 / Table 1 of the paper).

Twenty recurring architectural functions, organized by two axes:

* **period** — what has to already exist for this element to function at
  all (P1 substrate-realized ... P4 cognition-dependent). A map of
  dependency, not a ranking of sophistication.
* **group** — what an element fundamentally does, independent of what any
  particular system uses it for (infrastructure, operation, state,
  retention, cognition, direction).

An :class:`Element` is a recurring architectural function that remains
meaningful when the implementation used to realize it changes — not a
specific piece of code, product, or proprietary feature.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class Period(str, Enum):
    P1 = "P1 Substrate-realized"
    P2 = "P2 Infrastructure-dependent"
    P3 = "P3 Execution-dependent"
    P4 = "P4 Cognition-dependent"


class Group(str, Enum):
    INFRASTRUCTURE = "Infrastructure"
    OPERATION = "Operation"
    STATE = "State"
    RETENTION = "Retention"
    COGNITION = "Cognition"
    DIRECTION = "Direction"


@dataclass(frozen=True)
class Element:
    """One row of the candidate element inventory."""

    symbol: str  # e.g. "E_s"
    name: str
    period: Period
    group: Group

    def __str__(self) -> str:  # pragma: no cover - trivial
        return self.symbol


# --- Infrastructure (P1, substrate-realized) --------------------------------
C_e = Element("C_e", "Code Execution Environment", Period.P1, Group.INFRASTRUCTURE)
F_s = Element("F_s", "File System Environment", Period.P1, Group.INFRASTRUCTURE)
D_b = Element("D_b", "Structured Data Store", Period.P1, Group.INFRASTRUCTURE)
E_x = Element("E_x", "External System Interface", Period.P1, Group.INFRASTRUCTURE)

# --- Operation (P2, infrastructure-dependent) -------------------------------
R_t = Element("R_t", "Read Operation", Period.P2, Group.OPERATION)
W_t = Element("W_t", "Write Operation", Period.P2, Group.OPERATION)
L_t = Element("L_t", "Transform Operation", Period.P2, Group.OPERATION)
C_t = Element("C_t", "Communicate Operation", Period.P2, Group.OPERATION)

# --- State -------------------------------------------------------------------
E_s = Element("E_s", "Execution State", Period.P2, Group.STATE)
W_s = Element("W_s", "Workflow State", Period.P3, Group.STATE)
C_p = Element("C_p", "Checkpoint State", Period.P3, Group.STATE)

# --- Retention (P3/P4) --------------------------------------------------------
S_s = Element("S_s", "Session Memory", Period.P3, Group.RETENTION)
W_m = Element("W_m", "Working Memory", Period.P3, Group.RETENTION)
E_m = Element("E_m", "Episodic Memory", Period.P3, Group.RETENTION)
S_m = Element("S_m", "Semantic Memory", Period.P4, Group.RETENTION)
P_m = Element("P_m", "Procedural Memory", Period.P4, Group.RETENTION)

# --- Cognition -----------------------------------------------------------------
G_c = Element("G_c", "Generative Cognition", Period.P3, Group.COGNITION)
E_c = Element("E_c", "Encoding Cognition", Period.P3, Group.COGNITION)
P_c = Element("P_c", "Predictive Cognition", Period.P4, Group.COGNITION)

# --- Direction -----------------------------------------------------------------
A_s = Element("A_s", "Action Selection", Period.P4, Group.DIRECTION)

ELEMENTS: dict[str, Element] = {
    e.symbol: e
    for e in [
        C_e, F_s, D_b, E_x,
        R_t, W_t, L_t, C_t,
        E_s, W_s, C_p,
        S_s, W_m, E_m, S_m, P_m,
        G_c, E_c, P_c,
        A_s,
    ]
}


def get(symbol: str) -> Element:
    """Look up an element by its symbol, e.g. ``get("E_s")``."""
    try:
        return ELEMENTS[symbol]
    except KeyError as exc:
        raise KeyError(
            f"{symbol!r} is not in the candidate element inventory. "
            f"Known symbols: {sorted(ELEMENTS)}"
        ) from exc
