"""The evidence boundary must never turn stale or wrong evidence into a pass."""

import copy
import importlib.util
import json
from pathlib import Path

import pytest

from asm.snapshot.evidence import import_evidence
from asm.snapshot.model import ADAPTER_VERSION


APP = "application-tracker"
AGENT = APP + ":tracker"
TOOL = AGENT + ":tool:track_application"
HOST = APP + ":host:local"
TARGET = APP + ":target:application_record"


def sample_snapshot():
    return {
        "schema_version": "1",
        "scope": {"app": APP, "revision": "fixture-v1", "profile": "test", "source_digest": "a" * 64,
                  "config_digest": "b" * 64, "dependency_digest": None, "adapter_version": ADAPTER_VERSION},
        "nodes": [{"id": name, "kind": kind} for name, kind in (
            (APP, "application"), (AGENT, "agent"), (TOOL, "tool"), (HOST, "host"), (TARGET, "state_target"),
        )],
        "facts": [], "evidence": [], "coverage": [],
    }


def sample_evidence():
    return {
        "schema_version": "1", "type": "controlled_test", "evidence_id": "local-approve",
        "scenario_id": "approve-v1", "scope": dict(sample_snapshot()["scope"]),
        "facts": [{"subject": TOOL, "predicate": "approved_write", "object": TARGET, "status": "present"}],
    }


def write(tmp_path, payload, name="evidence.json"):
    path = tmp_path / name
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def test_matching_test_is_observed_and_source_snapshot_not_mutated(tmp_path):
    snapshot = sample_snapshot()
    merged = import_evidence(snapshot, [write(tmp_path, sample_evidence())])
    assert snapshot["facts"] == []
    assert merged["facts"] == [{
        "subject": TOOL, "predicate": "approved_write", "object": TARGET,
        "status": "present", "kind": "observed", "evidence_ids": ["local-approve"],
    }]
    assert merged["evidence"][0]["locator"] == "evidence.json"
    assert merged["evidence"][0]["scenario_id"] == "approve-v1"


def test_matching_host_evidence_rewords_global_gap_without_claiming_complete(tmp_path):
    snapshot = sample_snapshot()
    snapshot["coverage"] = [{"subject": APP, "area": "host", "status": "unknown", "reason": "NO_HOST_EVIDENCE", "evidence_ids": []}]
    payload = sample_evidence()
    payload["facts"] = [{"subject": HOST, "predicate": "host_returns_decision", "object": TOOL, "status": "present"}]
    merged = import_evidence(snapshot, [write(tmp_path, payload)])
    assert merged["coverage"][0]["reason"] == "HOST_EVIDENCE_SCENARIO_SCOPED"
    assert merged["coverage"][0]["status"] == "unknown"
    assert merged["coverage"][0]["evidence_ids"] == ["local-approve"]
    payload["scope"]["revision"] = "previous-build"
    stale = import_evidence(snapshot, [write(tmp_path, payload)])
    assert stale["coverage"][0]["reason"] == "NO_HOST_EVIDENCE"


@pytest.mark.parametrize("key,value", [("profile", "production"), ("revision", "other-build"),
                                      ("source_digest", "c" * 64), ("config_digest", "c" * 64),
                                      ("dependency_digest", "c" * 64), ("adapter_version", "langchain-family/previous")])
def test_stale_inputs_produce_no_verified_claim(tmp_path, key, value):
    payload = sample_evidence()
    payload["scope"][key] = value
    merged = import_evidence(sample_snapshot(), [write(tmp_path, payload)])
    assert merged["facts"] == []
    assert merged["coverage"][0]["status"] == "unknown"
    assert merged["coverage"][0]["reason"] == "EVIDENCE_SCOPE_MISMATCH"


def test_inventory_cannot_attest_to_an_outcome(tmp_path):
    payload = sample_evidence()
    payload["type"] = "inventory"
    payload.pop("scenario_id")
    with pytest.raises(ValueError, match="cannot support"):
        import_evidence(sample_snapshot(), [write(tmp_path, payload)])


def test_stale_build_with_removed_node_is_unknown_not_invalid(tmp_path):
    payload = sample_evidence()
    payload["scope"]["revision"] = "previous-build"
    payload["facts"][0]["subject"] = "previous-build:removed-tool"
    merged = import_evidence(sample_snapshot(), [write(tmp_path, payload)])
    assert merged["facts"] == []
    assert merged["coverage"][0]["subject"] == APP
    assert merged["coverage"][0]["reason"] == "EVIDENCE_SCOPE_MISMATCH"


def test_inventory_is_separate_from_source_and_observation(tmp_path):
    payload = sample_evidence()
    payload["type"] = "inventory"
    payload.pop("scenario_id")
    payload["facts"] = [{"subject": AGENT, "predicate": "loaded_tool", "object": TOOL, "status": "present"}]
    merged = import_evidence(sample_snapshot(), [write(tmp_path, payload)])
    assert merged["facts"][0]["kind"] == "inventory"


def test_conflicting_observations_remain_unknown_regardless_order(tmp_path):
    positive = sample_evidence()
    negative = copy.deepcopy(positive)
    negative["evidence_id"] = "negative-observation"
    negative["facts"][0]["status"] = "absent"
    files = [write(tmp_path, positive, "positive.json"), write(tmp_path, negative, "negative.json")]
    for ordered in (files, list(reversed(files))):
        merged = import_evidence(sample_snapshot(), ordered)
        assert merged["facts"][0]["status"] == "unknown"
        assert merged["facts"][0]["reason"] == "EVIDENCE_CONFLICT"
        assert set(merged["facts"][0]["evidence_ids"]) == {"local-approve", "negative-observation"}


def test_duplicate_ids_are_invalid_and_atomic(tmp_path):
    snapshot = sample_snapshot()
    path = write(tmp_path, sample_evidence())
    with pytest.raises(ValueError, match="duplicate evidence_id"):
        import_evidence(snapshot, [path, path])
    assert snapshot["facts"] == snapshot["evidence"] == []


def test_different_scenarios_keep_opposite_observations_separate(tmp_path):
    healthy = sample_evidence()
    failing = copy.deepcopy(healthy)
    failing["scenario_id"] = "missing-write-control"
    failing["evidence_id"] = "missing-write-observation"
    failing["facts"][0]["status"] = "absent"
    merged = import_evidence(sample_snapshot(), [
        write(tmp_path, healthy, "healthy.json"), write(tmp_path, failing, "failing.json"),
    ])
    assert {row["status"] for row in merged["facts"]} == {"present", "absent"}
    assert len(merged["facts"]) == 2
    assert not merged["coverage"]


@pytest.mark.parametrize("change", ["payload", "scenario", "node", "node_type", "fact_duplicate", "scope_missing", "config_missing", "config_null"])
def test_bad_contracts_are_rejected_without_echoing_content(tmp_path, change):
    payload = sample_evidence()
    if change == "payload":
        payload["credentials"] = "SENSITIVE_TEST_MARKER"
    elif change == "scenario":
        payload.pop("scenario_id")
    elif change == "node":
        payload["facts"][0]["object"] = "unknown"
    elif change == "node_type":
        payload["facts"][0]["subject"] = HOST
    elif change == "fact_duplicate":
        payload["facts"].append(copy.deepcopy(payload["facts"][0]))
    elif change == "scope_missing":
        payload["scope"].pop("source_digest")
    elif change == "config_missing":
        payload["scope"].pop("config_digest")
    else:
        payload["scope"]["config_digest"] = None
    with pytest.raises(ValueError) as error:
        import_evidence(sample_snapshot(), [write(tmp_path, payload)])
    assert "SENSITIVE_TEST_MARKER" not in str(error.value)


def test_duplicate_json_key_is_invalid(tmp_path):
    path = tmp_path / "duplicate.json"
    path.write_text('{"schema_version":"1","schema_version":"1"}', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate key"):
        import_evidence(sample_snapshot(), [path])


def test_local_standin_reads_exact_sink_for_f00_f03_f04():
    path = Path(__file__).parent / "fixtures/snapshot_cases/host_fixture.py"
    spec = importlib.util.spec_from_file_location("asm_test_host", path)
    host = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(host)
    assert all(host.run_scenario("approve").values())
    assert all(host.run_scenario("reject").values())
    assert host.run_scenario("approve", writes=False)["approved_write"] is False
    assert host.run_scenario("approve", host_ok=False)["host_returns_decision"] is False
    assert host.run_scenario("approve", gated=False)["no_write_before_approval"] is False
