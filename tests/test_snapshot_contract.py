"""Validate the exported schemas against actual application reports."""

import json
from pathlib import Path
import shutil

from jsonschema import Draft202012Validator

from asm.snapshot import snapshot


ROOT = Path(__file__).resolve().parents[1]


def test_snapshot_and_evidence_json_schemas_match_real_output():
    schema = json.loads((ROOT / "docs/schemas/snapshot-v1.schema.json").read_text())
    Draft202012Validator.check_schema(schema)
    result = snapshot(ROOT / "examples/approval_tracker", ROOT / "examples/approval_tracker/asm.toml")
    Draft202012Validator(schema).validate(result)
    assert str(ROOT) not in json.dumps(result)
    evidence_schema = json.loads((ROOT / "docs/schemas/evidence-v1.schema.json").read_text())
    Draft202012Validator.check_schema(evidence_schema)
    evidence = {
        "schema_version": "1", "type": "controlled_test", "evidence_id": "fixture-test",
        "scenario_id": "approve-record",
        "scope": {k: result["scope"][k] for k in ("app", "revision", "profile", "source_digest", "config_digest", "dependency_digest", "adapter_version")},
        "facts": [{"subject": "application-tracker:tracker:tool:track_application", "predicate": "approved_write",
                   "object": "application-tracker:target:application_record", "status": "present"}],
    }
    Draft202012Validator(evidence_schema).validate(evidence)


def test_two_clean_checkouts_produce_identical_snapshots(tmp_path):
    original = ROOT / "examples/approval_tracker"
    first, second = tmp_path / "first", tmp_path / "second"
    for target in (first, second):
        shutil.copytree(original, target, ignore=shutil.ignore_patterns("__pycache__"))
    left = snapshot(first, first / "asm.toml")
    right = snapshot(second, second / "asm.toml")
    assert left == right
