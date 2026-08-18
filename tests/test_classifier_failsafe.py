"""Regression tests for the fail-safe direction of operation classification.

`asm` exists to surface capability a declaration understates, so the one
error it must never make is reporting a mutating operation as a read. These
tests pin the three ways that used to happen: cross-tier evidence ordering,
the unclassified-defaults-to-read fallback, and the silent drop.
"""

import os

from asm.extraction import extract
from asm.extraction.adapters.common import build_composite
from asm.extraction.capability import Capability
from asm.extraction.classify import (
    FAIL_SAFE_OPERATION,
    classify_operation,
    resolve_operation,
)

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "mutating_tools_agent.py")


# --- cross-tier evidence: a weak read match must not beat a strong write one ---

def test_compound_name_resolves_to_more_capable_operation():
    for name in ["update_search_index", "delete_cached_query", "fetch_and_delete"]:
        c = classify_operation(name)
        assert c.operation == "W_t", f"{name} understated as {c.operation}"


def test_ambiguous_name_lowers_confidence():
    c = classify_operation("update_search_index")
    assert c.confidence == "low"
    assert c.needs_review
    assert "ambiguous" in c.reason


def test_unambiguous_name_keeps_high_confidence():
    c = classify_operation("search_flights")
    assert (c.operation, c.confidence) == ("R_t", "high")
    assert not c.needs_review


def test_expanded_write_verbs_are_recognized():
    for name in ["transfer_funds", "upsert_row", "patch_config", "submit_order",
                 "purge_logs", "sync_records", "archive_thread", "refresh_token"]:
        c = classify_operation(name)
        assert (c.operation, c.confidence) == ("W_t", "high"), name


# --- unclassified must not become a read, and must not vanish ---

def test_unclassified_stays_none_at_classification_time():
    c = classify_operation("frobnicate_widget")
    assert c.operation is None and c.confidence == "none"


def test_resolve_operation_applies_fail_safe_not_read():
    r = resolve_operation(classify_operation("frobnicate_widget"))
    assert r.operation == FAIL_SAFE_OPERATION == "W_t"
    assert r.operation != "R_t"
    assert r.confidence == "none" and r.needs_review


def test_resolve_operation_leaves_confident_classification_untouched():
    c = classify_operation("search_flights")
    assert resolve_operation(c) == c


def test_unclassified_tool_still_appears_in_the_formula():
    """The silent-drop path: a capability the classifier can't label must
    still be represented, or the identity understates the deployment."""
    composite = build_composite(
        "agent",
        capabilities=[
            Capability("frobnicate_widget", "agent", "W_t", "E_x",
                       confidence="none", reason="fail-safe"),
        ],
    )
    assert "(W_t+E_x)" in composite.notation()


def test_pure_state_rows_are_still_skipped():
    """operation=None is legitimate for workflow-state/delegation rows."""
    composite = build_composite(
        "agent",
        capabilities=[Capability("delegation", "agent", None)],
    )
    assert composite.notation() == "E_s-(G_c·W_m)"


# --- end-to-end through the generic adapter ---

def test_mutating_fixture_extracts_no_read_couplings():
    formula = extract(FIXTURE)["agent"].notation()
    assert "R_t" not in formula, formula
    assert formula.count("(W_t+") == 3, formula


def test_mutating_fixture_flags_ambiguous_rows_for_review():
    review = extract(FIXTURE)["agent"].metadata["review"]
    flagged = {r["tool"]: r["confidence"] for r in review}
    assert flagged["update_search_index"] == "low"
    assert flagged["delete_cached_query"] == "low"
    assert flagged["frobnicate_widget"] == "none"


def test_confident_fixture_produces_no_review_rows():
    """The paper's worked example must stay clean — no review noise."""
    vacation = os.path.join(os.path.dirname(__file__), "fixtures", "vacation_agent.py")
    for composite in extract(vacation):
        assert "review" not in composite.metadata, composite.name
