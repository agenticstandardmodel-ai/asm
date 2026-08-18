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
class Gated(Node):
    """A coupling (or leaf) preceded by an enforceable gate: ``(W_t+E_x)[gated]``."""

    child: Node

    def notation(self) -> str:
        return f"{self.child.notation()}[gated]"

    def as_item(self) -> str:
        return f"{self.child.as_item()}[gated]"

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


AnyNode = Union[Leaf, Coupling, Gated, Containment, Bond]
