"""
Heuristic classification of a tool function into an operation element
(Section 3.5, "Operation Semantics") and a substrate element.

This is deliberately a *heuristic, overridable* layer: the paper is
explicit that operation type has to reflect "the effect that the resolved
construction makes reachable ... rather than ... the operating-system,
transport, or display primitive used to implement it" — something only a
human or a much deeper semantic analysis can fully guarantee. The
classifier here gets the common cases right (as demonstrated by the
vacation-planning fixture) and always returns its confidence so callers
can flag low-confidence classifications for review instead of silently
trusting them.

Callers who know better can bypass this entirely by constructing
:class:`~asm.extraction.capability.Capability` objects directly, or by
passing a ``rules`` override to :func:`classify_operation` /
:func:`classify_substrate`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

# Ordered so more specific / higher-signal keywords are checked first.
READ_KEYWORDS = {
    "search", "get", "read", "list", "fetch", "find", "lookup", "query",
    "view", "retrieve", "load", "check", "show", "describe", "ls",
}
WRITE_KEYWORDS = {
    "book", "write", "save", "update", "delete", "create", "modify",
    "insert", "edit", "cancel", "remove", "set", "put", "persist",
    "store", "commit", "purchase", "pay", "charge", "register", "add",
}
TRANSFORM_KEYWORDS = {
    "execute", "run", "transform", "compute", "convert", "calculate",
    "render", "parse", "summarize", "translate", "format",
}
COMMUNICATE_KEYWORDS = {
    "send", "notify", "respond", "reply", "post", "message", "email",
    "publish", "alert", "broadcast",
}

# substrate hints keyed by whole *token* (after splitting an identifier on
# underscores/camelCase), so e.g. "help_center_api" doesn't spuriously
# match the "ce" token meant for "sandbox_ce" / "execute". Checked in order.
SUBSTRATE_HINTS: list[tuple[set[str], str]] = [
    ({"sandbox", "ce", "execute", "shell"}, "C_e"),
    ({"fs", "file", "files", "filesystem"}, "F_s"),
    ({"db", "database", "store", "table"}, "D_b"),
    ({"api", "http", "client"}, "E_x"),
]

DEFAULT_SUBSTRATE = "E_x"


def _tokenize(name: str) -> list[str]:
    """Split a function/tool name into lowercase tokens, handling both
    snake_case and camelCase."""
    name = re.sub(r"(?<!^)(?=[A-Z])", "_", name)  # camelCase -> snake_case
    return [t.lower() for t in re.split(r"[_\-\s]+", name) if t]


@dataclass
class Classification:
    operation: Optional[str]
    substrate: str
    confidence: str  # "high" | "low" | "none"
    reason: str = ""


def classify_operation(
    name: str,
    docstring: str = "",
    rules: Optional[dict[str, str]] = None,
) -> Classification:
    """Classify a tool's operation element from its name (and, as a weaker
    signal, its docstring). ``rules`` maps an exact tool name to an element
    symbol and always wins."""

    if rules and name in rules:
        return Classification(rules[name], DEFAULT_SUBSTRATE, "high", "explicit rule")

    tokens = _tokenize(name)
    doc_tokens = _tokenize(docstring.split(".")[0]) if docstring else []

    for token_set, symbol, label in (
        (READ_KEYWORDS, "R_t", "read"),
        (WRITE_KEYWORDS, "W_t", "write"),
        (TRANSFORM_KEYWORDS, "L_t", "transform"),
        (COMMUNICATE_KEYWORDS, "C_t", "communicate"),
    ):
        if tokens and tokens[0] in token_set:
            return Classification(symbol, DEFAULT_SUBSTRATE, "high", f"name starts with {label} verb {tokens[0]!r}")
        if any(t in token_set for t in tokens):
            return Classification(symbol, DEFAULT_SUBSTRATE, "high", f"name contains {label} verb")
        if any(t in token_set for t in doc_tokens):
            return Classification(symbol, DEFAULT_SUBSTRATE, "low", f"docstring suggests {label}")

    return Classification(None, DEFAULT_SUBSTRATE, "none", "no keyword match")


def classify_substrate(*identifiers: str) -> tuple[str, str]:
    """Classify the substrate element from one or more identifiers seen in
    the tool body (e.g. the base of a method call like ``flight_api.search``
    or a decorator argument). Returns ``(symbol, reason)``."""

    for ident in identifiers:
        if not ident:
            continue
        tokens = set(_tokenize(ident))
        for hint_tokens, symbol in SUBSTRATE_HINTS:
            hit = tokens & hint_tokens
            if hit:
                return symbol, f"identifier {ident!r} matched hint {sorted(hit)!r}"
    return DEFAULT_SUBSTRATE, "no substrate hint found; defaulted to external interface"
