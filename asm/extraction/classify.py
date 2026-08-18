"""
Heuristic classification of a tool function into an operation element
(Section 3.5, "Operation Semantics") and a substrate element.

This is deliberately a *heuristic, overridable* layer: the paper is
explicit that operation type has to reflect "the effect that the resolved
construction makes reachable ... rather than ... the operating-system,
transport, or display primitive used to implement it" — something only a
human or a much deeper semantic analysis can fully guarantee.

Because ``asm`` exists to catch *understated* capability, every ambiguity
here resolves in the fail-safe direction — toward the more capable
operation — and lowers its reported confidence rather than guessing
quietly. Two rules follow from that:

* **Ambiguous names resolve upward.** ``update_search_index`` contains
  both a write verb and a read verb. It is classified ``W_t`` (not
  ``R_t``) at ``low`` confidence, because silently calling a write a read
  is the one error this library must never make.
* **Unclassified is not "read".** :func:`classify_operation` returns
  ``None`` when it recognizes nothing, and callers assembling a formula
  must pass that through :func:`resolve_operation`, which applies the
  fail-safe operation and marks the row for review. An unrecognized tool
  never silently becomes a read coupling and never silently disappears.

Callers who know better can bypass this entirely by constructing
:class:`~asm.extraction.capability.Capability` objects directly, or by
passing a ``rules`` override to :func:`classify_operation` /
:func:`classify_substrate`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

READ_KEYWORDS = {
    "search", "get", "read", "list", "fetch", "find", "lookup", "query",
    "view", "retrieve", "load", "check", "show", "describe", "ls",
    "head", "stat", "exists", "count", "poll", "inspect", "browse",
    "scan", "peek", "enumerate",
}
WRITE_KEYWORDS = {
    "book", "write", "save", "update", "delete", "create", "modify",
    "insert", "edit", "cancel", "remove", "set", "put", "persist",
    "store", "commit", "purchase", "pay", "charge", "register", "add",
    # mutating verbs the original inventory missed — each of these was
    # returning "unclassified" and therefore silently defaulting to read.
    "upsert", "patch", "submit", "transfer", "purge", "sync", "archive",
    "append", "apply", "revoke", "grant", "approve", "reject", "assign",
    "reset", "rotate", "deploy", "provision", "terminate", "drop",
    "truncate", "rename", "move", "upload", "merge", "push", "enable",
    "disable", "refund", "subscribe", "unsubscribe", "activate",
    "deactivate", "close", "restore", "rollback", "migrate", "install",
    "uninstall", "clear", "flush", "evict", "expire", "detach", "attach",
    "refresh", "withdraw", "deposit", "issue", "revert",
}
TRANSFORM_KEYWORDS = {
    "execute", "run", "transform", "compute", "convert", "calculate",
    "render", "parse", "summarize", "translate", "format",
    "evaluate", "exec", "compile", "encode", "decode", "serialize",
    "deserialize", "normalize", "aggregate", "rank", "score", "embed",
}
COMMUNICATE_KEYWORDS = {
    "send", "notify", "respond", "reply", "post", "message", "email",
    "publish", "alert", "broadcast",
    "emit", "dispatch", "forward", "share", "comment", "announce",
    "escalate", "ping", "page", "sms", "dm",
}

# Operation elements ordered most-capable → least-capable. When a name
# carries evidence for more than one tier, the most capable wins: a tool
# that both writes and reads is a write.
CAPABILITY_ORDER: tuple[str, ...] = ("W_t", "C_t", "L_t", "R_t")

# Tiers are checked as a set, not in priority order — see _match_tiers.
_TIERS: tuple[tuple[set[str], str, str], ...] = (
    (WRITE_KEYWORDS, "W_t", "write"),
    (COMMUNICATE_KEYWORDS, "C_t", "communicate"),
    (TRANSFORM_KEYWORDS, "L_t", "transform"),
    (READ_KEYWORDS, "R_t", "read"),
)

# What an unrecognized operation becomes when a formula has to be built
# anyway. Fail-safe: assume the most capable operation and flag it, rather
# than assuming the least capable one and hiding it.
FAIL_SAFE_OPERATION = "W_t"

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

    @property
    def needs_review(self) -> bool:
        """True when this classification should not be trusted silently."""
        return self.confidence != "high"


def _rank(symbol: str) -> int:
    return CAPABILITY_ORDER.index(symbol)


def _match_tiers(tokens: list[str]) -> dict[str, tuple[str, str, bool]]:
    """Collect evidence from *every* tier, not just the first that hits.

    Returns ``{symbol: (label, matched_token, matched_at_head)}``.
    """
    hits: dict[str, tuple[str, str, bool]] = {}
    if not tokens:
        return hits
    for keywords, symbol, label in _TIERS:
        matched = [t for t in tokens if t in keywords]
        if matched:
            hits[symbol] = (label, matched[0], tokens[0] in keywords)
    return hits


def _resolve(hits: dict[str, tuple[str, str, bool]], source: str) -> Classification:
    """Pick a winner from cross-tier evidence, preferring capability."""
    winner = min(hits, key=_rank)
    label, token, at_head = hits[winner]

    if len(hits) == 1:
        position = "starts with" if at_head else "contains"
        return Classification(
            winner, DEFAULT_SUBSTRATE, "high",
            f"{source} {position} {label} verb {token!r}",
        )

    others = ", ".join(
        f"{hits[s][1]!r}({hits[s][0]})"
        for s in sorted(hits, key=_rank) if s != winner
    )
    return Classification(
        winner, DEFAULT_SUBSTRATE, "low",
        f"ambiguous {source}: {token!r}({label}) vs {others}; "
        f"resolved to most-capable {winner} — review",
    )


def classify_operation(
    name: str,
    docstring: str = "",
    rules: Optional[dict[str, str]] = None,
) -> Classification:
    """Classify a tool's operation element from its name (and, as a weaker
    signal, its docstring). ``rules`` maps an exact tool name to an element
    symbol and always wins.

    Returns ``operation=None`` with ``confidence="none"`` when nothing is
    recognized — callers building a formula should route that through
    :func:`resolve_operation` rather than substituting a default.
    """

    if rules and name in rules:
        return Classification(rules[name], DEFAULT_SUBSTRATE, "high", "explicit rule")

    hits = _match_tiers(_tokenize(name))
    if hits:
        return _resolve(hits, "name")

    doc_tokens = _tokenize(docstring.split(".")[0]) if docstring else []
    doc_hits = _match_tiers(doc_tokens)
    if doc_hits:
        resolved = _resolve(doc_hits, "docstring")
        # Docstring evidence is always weaker than a name match.
        return Classification(
            resolved.operation, DEFAULT_SUBSTRATE, "low", resolved.reason,
        )

    return Classification(None, DEFAULT_SUBSTRATE, "none", "no keyword match")


def resolve_operation(classification: Classification) -> Classification:
    """Apply the fail-safe policy so an unclassified tool still appears in
    the derived formula — as the most capable operation, explicitly marked
    for review.

    This is what keeps an unrecognized tool from either silently becoming
    a read coupling or silently vanishing from the structural identity.
    """
    if classification.operation is not None:
        return classification
    return Classification(
        FAIL_SAFE_OPERATION,
        classification.substrate,
        "none",
        f"unclassified operation; assumed most-capable {FAIL_SAFE_OPERATION} "
        f"under fail-safe policy — review",
    )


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
