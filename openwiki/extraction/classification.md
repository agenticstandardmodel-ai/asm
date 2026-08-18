---
type: concept
title: Fail-Safe Operation and Substrate Classification (asm.extraction.classify)
description: The keyword-tier heuristic that classifies a tool name into an operation/substrate element pair, the cross-tier most-capable-wins resolution rule, and the fail-safe contract that keeps unrecognized tools from becoming reads or vanishing.
tags: [classification, fail-safe, extraction, heuristic]
---

# Fail-Safe Classification (`asm.extraction.classify`)

This module is the heuristic layer that infers an
[`Element`](../core-model/elements.md)-typed operation and substrate for a
tool purely from its **name** (and, more weakly, its docstring) — extraction
never executes a tool body, so this is deliberately an *overridable
heuristic*, not a guarantee. What makes it load-bearing is the **fail-safe
contract**: because `asm` exists to catch capability a declaration
*understates*, every ambiguity here must resolve toward the more capable
operation, never toward the least-privileged one, and never disappear
silently.

## Keyword tiers and `CAPABILITY_ORDER`

Four keyword sets, one per operation element, checked against the tokens of
a tool's name (`_tokenize`, which splits camelCase/snake_case into lowercase
tokens):

| Tier | Element | Sample keywords |
|---|---|---|
| `WRITE_KEYWORDS` | `W_t` | `book`, `write`, `save`, `update`, `delete`, `create`, `upsert`, `patch`, `submit`, `transfer`, `purge`, `refund`, ... |
| `COMMUNICATE_KEYWORDS` | `C_t` | `send`, `notify`, `respond`, `post`, `email`, `publish`, `broadcast`, `escalate`, ... |
| `TRANSFORM_KEYWORDS` | `L_t` | `execute`, `run`, `transform`, `compute`, `convert`, `render`, `parse`, `encode`, ... |
| `READ_KEYWORDS` | `R_t` | `search`, `get`, `read`, `list`, `fetch`, `find`, `lookup`, `query`, `check`, ... |

`CAPABILITY_ORDER = ("W_t", "C_t", "L_t", "R_t")` orders these
most-capable → least-capable. `_TIERS` pairs each keyword set with its
symbol/label; `_match_tiers(tokens)` collects evidence from **every** tier a
name's tokens hit (not just the first match), returning
`{symbol: (label, matched_token, matched_at_head)}`.

### Cross-tier resolution: most-capable wins

`_resolve(hits, source)` picks the winner via `min(hits, key=_rank)` where
`_rank` is the index into `CAPABILITY_ORDER` — i.e. the *lowest* index
(most capable) wins regardless of which tier matched first or how many
tokens matched.

* If exactly one tier hit, confidence is `"high"` and the reason names the
  matched verb (e.g. `"name starts with write verb 'book'"`).
* If more than one tier hit (an **ambiguous** name like
  `update_search_index`, whose tokens include both the write verb `update`
  and the read verb `search`), confidence drops to `"low"` and the reason
  spells out every competing tier explicitly: `"ambiguous name: 'update'(write)
  vs 'search'(read); resolved to most-capable W_t — review"`.

### `classify_operation(name, docstring="", rules=None)`

The public entry point. Resolution order:

1. `rules[name]` (an exact-name override dict) always wins, confidence
   `"high"`, reason `"explicit rule"` — this is the per-tool override
   mechanism adapters (or callers) can use to bypass the heuristic entirely.
2. Tokenized **name** evidence via `_match_tiers`/`_resolve`.
3. Tokenized **docstring** evidence (only the first sentence, split on
   `"."`) — always demoted to confidence `"low"` even if a single tier
   matched, since docstring evidence is inherently weaker than a name
   match.
4. If nothing matched anywhere: `Classification(None, DEFAULT_SUBSTRATE,
   "none", "no keyword match")` — **not** a default operation. Callers must
   not substitute one themselves.

### `resolve_operation(classification)`: the fail-safe step

```python
FAIL_SAFE_OPERATION = "W_t"

def resolve_operation(classification: Classification) -> Classification:
    if classification.operation is not None:
        return classification
    return Classification(FAIL_SAFE_OPERATION, classification.substrate, "none",
        f"unclassified operation; assumed most-capable {FAIL_SAFE_OPERATION} under fail-safe policy — review")
```

Every adapter must route its `classify_operation()` result through this
before building a `Capability` (`docs/EXTENDING.md`'s "Classifying
operations: the fail-safe contract"). This is what turns an unrecognized
tool name like `frobnicate_widget` into a **`W_t`, confidence `"none"`** row
instead of either silently defaulting to `R_t` or disappearing.

Two invariants this preserves, stated in `docs/EXTENDING.md` and pinned by
tests:

* **An unrecognized tool never becomes a read.** Defaulting to `R_t` would
  let an unknown tool masquerade as the least-privileged element.
* **An unrecognized tool never disappears.** [`build_composite`](overview.md#assembling-a-composite-adapterscommonbuild_composite)
  skips rows with `operation=None`, which is correct only for genuine
  pure-state/delegation rows — an unclassified *tool* reaching that branch
  with `operation=None` would be silently dropped from the formula, which
  is exactly the understatement `asm` exists to prevent.

## Substrate classification: `classify_substrate`

```python
SUBSTRATE_HINTS: list[tuple[set[str], str]] = [
    ({"sandbox", "ce", "execute", "shell"}, "C_e"),
    ({"fs", "file", "files", "filesystem"}, "F_s"),
    ({"db", "database", "store", "table"}, "D_b"),
    ({"api", "http", "client"}, "E_x"),
]
DEFAULT_SUBSTRATE = "E_x"
```

`classify_substrate(*identifiers)` tokenizes each identifier passed to it
(typically `attribute_call_bases()` results from a tool's body, e.g.
`flight_api` from `flight_api.search(...)`) and checks the *whole-token* set
against each hint set in order, returning the first match. Whole-token
matching is deliberate: `SUBSTRATE_HINTS` checks tokens after splitting on
underscores/camelCase specifically so e.g. `help_center_api` doesn't
spuriously match a `"ce"` token meant for `sandbox_ce`/`execute` — it only
matches the `"api"` token. No hint match falls back to `DEFAULT_SUBSTRATE =
"E_x"` (external interface) — the substrate side has no fail-safe direction
to defend since substrate type doesn't carry a capability-severity ordering
the way operation does.

## `Classification` and `needs_review`

```python
@dataclass
class Classification:
    operation: Optional[str]
    substrate: str
    confidence: str  # "high" | "low" | "none"
    reason: str = ""

    @property
    def needs_review(self) -> bool:
        return self.confidence != "high"
```

Adapters must carry `confidence` and `reason` through onto the
[`Capability`](overview.md#the-capability-intermediate-representation) they
build — an adapter that drops these fields produces an identity that looks
more certain than it is (`docs/EXTENDING.md`). `Capability.needs_review`
mirrors this but also requires `operation is not None` (a pure-state row
with no operation is never "in review"). Every `needs_review` row surfaces
in `composite.metadata["review"]`, which `asm extract`/`asm diff` print as
`NEEDS REVIEW` (see [CLI](../cli.md)).

## Focused tests

`tests/fixtures/mutating_tools_agent.py` is purpose-built around this
contract: three tools whose names understate what they do —
`update_search_index` (ambiguous: write verb `update` + read verb `search`),
`delete_cached_query` (ambiguous: write verb `delete` + read verb `query`),
and `frobnicate_widget` (no keyword evidence at all, in either the name or
the docstring). The docstring notes: "Before the classifier resolved
evidence across tiers, all three extracted as read couplings — the exact
understatement `asm` exists to catch."

* `tests/test_classify.py` — baseline unit coverage: read/write/transform/
  communicate verbs each classify correctly; unknown verbs return
  `operation=None, confidence="none"`; an explicit `rules=` override wins;
  substrate hints resolve `flight_api`→`E_x`, `itinerary_db`→`D_b`,
  `local_fs`→`F_s`, `sandbox_client`→`C_e`, and no hints→`E_x`.
* `tests/test_classifier_failsafe.py` — the regression suite pinning the
  three ways this used to fail: cross-tier evidence ordering
  (`test_compound_name_resolves_to_more_capable_operation`,
  `test_ambiguous_name_lowers_confidence`), the unclassified-defaults-to-read
  fallback (`test_unclassified_stays_none_at_classification_time`,
  `test_resolve_operation_applies_fail_safe_not_read`), and the silent drop
  (`test_unclassified_tool_still_appears_in_the_formula`,
  `test_pure_state_rows_are_still_skipped`). End-to-end:
  `test_mutating_fixture_extracts_no_read_couplings` asserts the mutating
  fixture's extracted formula contains zero `R_t` couplings and exactly
  three `W_t+` couplings.

## Validation

```bash
pytest -q tests/test_classify.py tests/test_classifier_failsafe.py
```

## Related pages

* [Extraction Pipeline Overview](overview.md) — where `classify_operation`/`resolve_operation`/`classify_substrate` are called from, and how their output becomes a `Capability`.
* [Adding a New Framework Adapter](extending-adapters.md) — the extension-surface recipe that requires new adapters to follow this same contract.
