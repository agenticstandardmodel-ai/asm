"""
The structural formula AST and its condensed notation (Section 3.6 /
Table 2 of the paper).

A structural formula records the *instantiated elements* of a composite
and the *required relationships* among them:

* ``X-Y``        a required structural relationship between X and Y
* ``X-(Y·Z)``    Y and Z each attach directly to the same parent X
* ``X+Y``        operation X performed against substrate Y, e.g. ``R_t+D_b``
* ``⟨...⟩_scope`` a containment scope in which one or more couplings resolve
* ``[gated]``    a gate is structurally present before the annotated
                  operation can execute
* ``[terminal, gated, reversible]`` explicit coupling motifs; omitted
                  dimensions are unexamined, not negative assertions

This module intentionally keeps the AST small and literal: it mirrors the
notation table rather than trying to be a general graph-rewriting system.
Root-level composition ("what attaches to execution state") is expressed
as a :class:`Bond` whose parent is usually ``E_s``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Union

from asm.elements import Element, get as get_element


class Node:
    """Base class for every node in a structural formula."""

    def notation(self) -> str:
        """Render this node as it would appear at the *top level* of a
        formula (unwrapped)."""
        raise NotImplementedError

    def as_item(self) -> str:
        """Render this node as it would appear as one item inside a
        dot-list or containment scope (wrapped in parens where the
        notation table requires it)."""
        return self.notation()

    def elements(self) -> Iterable[Element]:
        """Yield every :class:`~asm.elements.Element` referenced by this
        node (for graph construction)."""
        raise NotImplementedError


@dataclass(frozen=True)
class Leaf(Node):
    """A bare element, e.g. ``G_c`` or ``W_m``."""

    symbol: str

    def __post_init__(self):
        get_element(self.symbol)  # validates the symbol

    def notation(self) -> str:
        return self.symbol

    def elements(self) -> Iterable[Element]:
        yield get_element(self.symbol)


@dataclass(frozen=True)
class Coupling(Node):
    """An operation performed against a substrate: ``R_t+E_x``."""

    operation: str
    substrate: str

    def __post_init__(self):
        get_element(self.operation)
        get_element(self.substrate)

    def notation(self) -> str:
        return f"{self.operation}+{self.substrate}"

    def as_item(self) -> str:
        return f"({self.notation()})"

    def elements(self) -> Iterable[Element]:
        yield get_element(self.operation)
        yield get_element(self.substrate)


@dataclass(frozen=True)
class Motifs(Node):
    """The manuscript's structural motifs for one operation/substrate pair.

    ``None`` means the dimension is unexamined. In particular, a bare
    coupling does not mean ungated, terminal, or irreversible. Reversibility
    is meaningful only for writes. This node records supplied structural
    annotations; constructing it does not establish source or runtime proof.
    """

    child: Coupling
    propagation: str | None = None
    gating: str | None = None
    reversibility: str | None = None

    def __post_init__(self):
        if not isinstance(self.child, Coupling):
            raise TypeError("Motifs must annotate one Coupling")
        for dimension, allowed in (
            ("propagation", (None, "terminal", "propagating")),
            ("gating", (None, "gated", "ungated")),
            ("reversibility", (None, "reversible", "irreversible")),
        ):
            value = getattr(self, dimension)
            if value not in allowed:
                raise ValueError(f"Invalid {dimension} motif: {value!r}")
        if self.reversibility is not None and self.child.operation != "W_t":
            raise ValueError("Reversibility is defined only for W_t couplings")

    def to_dict(self) -> dict[str, str | None]:
        return {
            "propagation": self.propagation,
            "gating": self.gating,
            "reversibility": self.reversibility,
        }

    def _annotation(self) -> str:
        tags = [value for value in self.to_dict().values() if value is not None]
        return f"[{', '.join(tags)}]" if tags else ""

    def notation(self) -> str:
        return self.child.notation() + self._annotation()

    def as_item(self) -> str:
        return self.child.as_item() + self._annotation()

    def elements(self) -> Iterable[Element]:
        yield from self.child.elements()


@dataclass(frozen=True)
class Gated(Node):
    """A structurally recorded gate: ``(W_t+E_x)[gated]``.

    The annotation does not prove that a configured gate was enforced at
    runtime. Prefer :class:`Motifs` when recording other coupling motifs too.
    """

    child: Node

    def __post_init__(self):
        if isinstance(self.child, Motifs) and self.child.gating == "ungated":
            raise ValueError("A coupling cannot be both gated and ungated")

    def notation(self) -> str:
        if isinstance(self.child, Motifs):
            return self._motifs().notation()
        return f"{self.child.notation()}[gated]"

    def as_item(self) -> str:
        if isinstance(self.child, Motifs):
            return self._motifs().as_item()
        return f"{self.child.as_item()}[gated]"

    def _motifs(self) -> Motifs:
        return Motifs(self.child.child, self.child.propagation, "gated", self.child.reversibility)

    def elements(self) -> Iterable[Element]:
        yield from self.child.elements()


@dataclass(frozen=True)
class Containment(Node):
    """A containment scope: ``⟨(R_t+F_s)·(W_t+F_s)·(L_t+C_e)⟩_sandbox``."""

    children: tuple[Node, ...]
    scope: str = "sandbox"

    def notation(self) -> str:
        inner = "·".join(c.as_item() for c in self.children)
        return f"⟨{inner}⟩_{self.scope}"

    def as_item(self) -> str:
        return self.notation()

    def elements(self) -> Iterable[Element]:
        for c in self.children:
            yield from c.elements()


@dataclass(frozen=True)
class Bond(Node):
    """A required structural relationship. With one child this renders as
    an explicit chain (``E_c-P_c``); with multiple children it renders as
    a parenthesized dot-list attached to the parent (``E_s-(G_c·W_m)``)."""

    parent: Node
    children: tuple[Node, ...] = field(default_factory=tuple)

    def notation(self) -> str:
        if not self.children:
            return self.parent.notation()
        if len(self.children) == 1:
            return f"{self.parent.notation()}-{self.children[0].as_item() if isinstance(self.children[0], Bond) else self.children[0].notation()}"
        inner = "·".join(c.as_item() for c in self.children)
        return f"{self.parent.notation()}-({inner})"

    def as_item(self) -> str:
        return f"({self.notation()})"

    def elements(self) -> Iterable[Element]:
        yield from self.parent.elements()
        for c in self.children:
            yield from c.elements()


@dataclass(frozen=True)
class Formula:
    """The complete structural formula for one composite (one agent)."""

    root: Bond

    def notation(self) -> str:
        return self.root.notation()

    def elements(self) -> list[Element]:
        # de-duplicate while preserving first-seen order
        seen: dict[str, Element] = {}
        for el in self.root.elements():
            seen.setdefault(el.symbol, el)
        return list(seen.values())

    def __str__(self) -> str:
        return self.notation()


AnyNode = Union[Leaf, Coupling, Motifs, Gated, Containment, Bond]
