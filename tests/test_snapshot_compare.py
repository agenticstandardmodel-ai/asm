"""Independent policy/identity oracles, including no-vacuous-pass controls."""

import copy
import json

import pytest

from asm.cli import main
from asm.snapshot.compare import compare_snapshots, evaluate_policy, validate_policy
from asm.snapshot.model import ADAPTER_VERSION, finalize, fingerprint, validate_snapshot


def sample():
    def node(id, kind, **attrs):
        return {"id": id, "kind": kind, "label": id, "attributes": attrs, "evidence_ids": ["src-1"]}
    return finalize({
        "schema_version": "1",
        "scope": {"app": "app", "profile": "test", "revision": "base", "adapter_version": ADAPTER_VERSION,
                  "source_digest": "a" * 64, "config_digest": "b" * 64, "dependency_digest": None, "entrypoints": ["agent"]},
        "nodes": [node("app", "application"), node("app:agent", "agent", framework="langchain", constructor="create_agent"),
                  node("app:tool", "tool", public_name="write_record", operation="W_t", substrate="E_x"),
                  node("app:target", "state_target"), node("app:host", "host"), node("app:approval", "approval_rule")],
        "edges": [{"source": "app:agent", "target": "app:tool", "relation": "registers_tool",
                   "attributes": {}, "evidence_ids": ["src-1"]},
                  {"source": "app:tool", "target": "app:approval", "relation": "requires_approval", "attributes": {}, "evidence_ids": ["src-1"]}],
        "facts": [{"subject": "app:tool", "predicate": "requires_approval", "object": "app:tool",
                   "kind": "declared", "status": "present", "evidence_ids": ["src-1"]}],
        "evidence": [{"id": "src-1", "type": "source", "locator": "agent.py:12", "sha256": "c" * 64}],
        "coverage": [],
    })


def policy(*checks):
    return {"schema_version": "1", "checks": list(checks) or [{"id": "gate", "subject": "app:tool",
            "predicate": "requires_approval", "object": "app:tool", "kind": "declared"}]}


def observed_check():
    return {"id": "outcome", "subject": "app:tool", "predicate": "approved_write", "object": "app:target",
            "kind": "observed", "scenario_id": "approve-exact-record"}


def remove_gate(value):
    value["facts"][0]["status"] = "absent"
    value["edges"] = [e for e in value["edges"] if e["relation"] != "requires_approval"]
    value["nodes"] = [n for n in value["nodes"] if n["kind"] != "approval_rule"]
    return finalize(value)


def test_provenance_changes_preserve_semantic_identity():
    before = sample()
    after = copy.deepcopy(before)
    after["scope"]["revision"] = "different-commit"
    after["scope"]["source_digest"] = "d" * 64
    after["evidence"][0]["locator"] = "moved/tools.py:87"
    after["nodes"][1]["label"] = "different display label"
    after["nodes"].reverse()
    assert fingerprint(before) == fingerprint(after)
    report = compare_snapshots(before, finalize(after))
    assert not report["drifted"]
    assert report["comparison_status"] == "unchanged"


def test_relation_drift_can_leave_formula_unchanged():
    before, after = sample(), sample()
    after["edges"].append({"source": "app:agent", "target": "app:tool", "relation": "routes_to", "attributes": {"order": 1}, "evidence_ids": ["src-1"]})
    after = finalize(after)
    assert before["formula"] == after["formula"]
    report = compare_snapshots(before, after, fail_on_drift=True)
    assert report["exit_code"] == 2
    assert report["drifted"]


def test_order_inside_control_path_is_semantic():
    before = sample()
    before["edges"][0]["attributes"]["path"] = ["approve", "write"]
    after = copy.deepcopy(before)
    after["edges"][0]["attributes"]["path"].reverse()
    assert fingerprint(before) != fingerprint(after)


def test_head_must_satisfy_policy_even_when_baseline_also_fails():
    before = sample()
    before = remove_gate(before)
    report = compare_snapshots(before, before, policy())
    assert not report["drifted"]
    assert report["checks"][0]["status"] == "fail"
    assert report["exit_code"] == 2


def test_no_fact_is_unknown_never_vacuous_success():
    before, after = sample(), sample()
    after["facts"] = []
    report = compare_snapshots(before, finalize(after), policy())
    assert report["exit_code"] == 3
    assert report["checks"][0]["reason"] == "NO_MATCHING_EVIDENCE"


def test_source_does_not_prove_observed_outcome():
    report = compare_snapshots(sample(), sample(), policy(observed_check()))
    assert report["exit_code"] == 3


def test_failure_takes_precedence_over_neighboring_unknown():
    head = sample()
    head = remove_gate(head)
    report = compare_snapshots(sample(), finalize(head), policy(policy()["checks"][0], observed_check()))
    assert [r["status"] for r in report["checks"]] == ["fail", "unknown"]
    assert report["exit_code"] == 2


@pytest.mark.parametrize("key,value", [("app", "another"), ("profile", "prod"), ("entrypoints", ["other"])])
def test_incompatible_snapshot_pairs_rejected(key, value):
    head = sample()
    head["scope"][key] = value
    with pytest.raises(ValueError):
        compare_snapshots(sample(), head)


def test_source_coverage_loss_is_unknown_not_confirmed_removal():
    before, after = sample(), sample()
    after["edges"] = [e for e in after["edges"] if e["relation"] != "registers_tool"]
    after["coverage"] = [{"subject": "app:agent", "area": "tools", "status": "unknown", "reason": "DYNAMIC_TOOL_FACTORY", "evidence_ids": []}]
    report = compare_snapshots(before, finalize(after), fail_on_drift=True)
    assert report["fingerprints_differ"]
    assert not report["drifted"]
    assert report["exit_code"] == 3
    assert report["changes"]["edges"]["removed"][0]["determination"] == "unknown"


def test_host_gap_does_not_hide_known_routing_change():
    before, after = sample(), sample()
    after["edges"].append({"source": "app:agent", "target": "app:tool", "relation": "routes_to", "attributes": {}, "evidence_ids": ["src-1"]})
    after["coverage"] = [{"subject": "app", "area": "host", "status": "unknown", "reason": "NO_HOST_EVIDENCE", "evidence_ids": []}]
    assert compare_snapshots(before, finalize(after), fail_on_drift=True)["exit_code"] == 2


def test_required_unknown_and_informational_unknown_are_distinct():
    after = sample()
    after["coverage"] = [{"subject": "app", "area": "host", "status": "unknown", "reason": "NO_HOST_EVIDENCE", "evidence_ids": []}]
    assert compare_snapshots(sample(), finalize(after), policy())["exit_code"] == 0
    assert compare_snapshots(sample(), finalize(after), policy(observed_check()))["exit_code"] == 3


def test_unsupported_schema_tampering_and_dangling_edges_rejected():
    with pytest.raises(ValueError, match="schema"):
        validate_snapshot({"schema_version": "2"})
    broken = sample()
    broken["nodes"][0]["attributes"]["changed"] = True
    with pytest.raises(ValueError, match="fingerprint"):
        validate_snapshot(broken)
    broken = sample()
    broken["edges"][0]["target"] = "not-found"
    with pytest.raises(ValueError, match="missing node"):
        finalize(broken)


def test_source_cannot_be_relabeled_as_observation():
    broken = sample()
    broken["facts"][0].update(kind="observed", predicate="approved_write", object="app:target")
    with pytest.raises(ValueError, match="evidence type"):
        finalize(broken)


def test_observation_must_name_the_required_scenario():
    head = sample()
    head["evidence"].append({"id": "test-1", "type": "controlled_test", "locator": "test.json",
                             "scope": {k: head["scope"][k] for k in ("app", "revision", "profile", "source_digest", "config_digest", "dependency_digest", "adapter_version")},
                             "scenario_id": "different-scenario"})
    head["facts"].append({"subject": "app:tool", "predicate": "approved_write", "object": "app:target",
                          "kind": "observed", "status": "present", "evidence_ids": ["test-1"]})
    head = finalize(head)
    assert compare_snapshots(sample(), head, policy(observed_check()))["exit_code"] == 3
    head["evidence"][-1]["scenario_id"] = "approve-exact-record"
    assert compare_snapshots(sample(), finalize(head), policy(observed_check()))["exit_code"] == 0


def test_empty_policy_and_scenario_free_observation_rejected():
    with pytest.raises(ValueError):
        validate_policy({"schema_version": "1", "checks": []})
    check = observed_check()
    check.pop("scenario_id")
    with pytest.raises(ValueError, match="scenario"):
        validate_policy(policy(check))


def test_direct_policy_api_validates_evidence_kind():
    forged = sample()
    forged["facts"] = [{"subject": "app:tool", "predicate": "approved_write", "object": "app:target",
                        "kind": "observed", "status": "present", "evidence_ids": ["src-1"]}]
    forged["evidence"][0]["scenario_id"] = "approve-exact-record"
    with pytest.raises(ValueError, match="evidence type"):
        evaluate_policy(forged, policy(observed_check()))


def test_declared_fact_cannot_disagree_with_graph_projection():
    forged = sample()
    forged["facts"][0]["status"] = "absent"
    with pytest.raises(ValueError, match="typed graph"):
        finalize(forged)


def test_known_target_write_change_survives_unrelated_classification_gap():
    before, after = sample(), sample()
    before["edges"].append({"source": "app:tool", "target": "app:target", "relation": "may_write", "attributes": {}, "evidence_ids": ["src-1"]})
    for value, status in ((before, "present"), (after, "absent")):
        value["facts"].append({"subject": "app:tool", "predicate": "may_write", "object": "app:target",
                              "kind": "declared", "status": status, "evidence_ids": ["src-1"]})
        value["coverage"].append({"subject": "app:tool", "area": "effects", "status": "unknown",
                                 "reason": "HEURISTIC_OPERATION_REQUIRES_REVIEW", "evidence_ids": ["src-1"]})
    result = compare_snapshots(finalize(before), finalize(after), fail_on_drift=True)
    assert result["exit_code"] == 2
    assert result["changes"]["edges"]["removed"][0]["determination"] == "confirmed"


def test_cli_validates_input_and_preserves_unknown_exit(tmp_path, capsys):
    base = tmp_path / "base.json"
    head = tmp_path / "head.json"
    required = tmp_path / "policy.json"
    base.write_text(json.dumps(sample()))
    head.write_text(json.dumps(sample()))
    required.write_text(json.dumps(policy(observed_check())))
    assert main(["compare", str(base), str(head), "--policy", str(required), "--format", "json"]) == 3
    assert json.loads(capsys.readouterr().out)["policy_status"] == "unknown"
    head.write_text('{"schema_version":"99"}')
    assert main(["compare", str(base), str(head)]) == 1
    assert "unsupported" in capsys.readouterr().err
