"""F00-F05 acceptance through an installed wheel, with a real local fixture.

Run from outside this checkout. ``--runtime-python`` can select a separate
environment with the exact fixture framework pins; ASM itself stays lightweight.
Only this explicitly invoked harness executes the locally authored fixture.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


REPOSITORY = Path(__file__).resolve().parents[1]
FIXTURES = REPOSITORY / "tests/fixtures/snapshot_cases"
APP = "application-tracker"
AGENT = APP + ":tracker"
TOOL = AGENT + ":tool:track_application"
TARGET = APP + ":target:application_record"
HOST = APP + ":host:local"
SCENARIO = "approval-local-host-v1"


def dump(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    return path


def check(check_id, subject, predicate, obj, kind="declared"):
    row = {"id": check_id, "subject": subject, "predicate": predicate, "object": obj, "kind": kind}
    if kind == "observed":
        row["scenario_id"] = SCENARIO
    return row


def policy(*checks):
    return {"schema_version": "1", "checks": list(checks)}


def cli(*args, expected=0):
    # -I deliberately ignores a source checkout/PYTHONPATH for the consumer.
    process = subprocess.run([sys.executable, "-I", "-m", "asm.cli", *map(str, args)],
                             capture_output=True, text=True, timeout=30)
    if process.returncode != expected:
        raise AssertionError(f"CLI exit {process.returncode}, wanted {expected}: {args}\n{process.stdout}\n{process.stderr}")
    try:
        return json.loads(process.stdout)
    except json.JSONDecodeError as exc:
        raise AssertionError(f"CLI did not emit JSON:\n{process.stdout}\n{process.stderr}") from exc


def source_snapshot(root, revision, evidence=None):
    args = ["snapshot", "--root", root, "--config", root / "asm.toml", "--revision", revision]
    for path in evidence or []:
        args.extend(["--evidence", path])
    return cli(*args)


def fact(snapshot, predicate):
    matches = [row for row in snapshot["facts"] if row["subject"] == TOOL and row["predicate"] == predicate and row["kind"] == "declared"]
    assert len(matches) == 1, (predicate, matches)
    return matches[0]["status"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime-python", default=sys.executable, help="interpreter with exact fixture framework pins")
    parser.add_argument("--output", type=Path, help="write complete measured reports")
    args = parser.parse_args()
    # Query from isolated mode, never import the repository version by accident.
    probe = subprocess.run([sys.executable, "-I", "-c",
        "import asm, importlib.metadata, json; print(json.dumps({'path':asm.__file__,'version':importlib.metadata.version('agentic-structural-model')}))"],
        check=True, capture_output=True, text=True)
    installed = json.loads(probe.stdout)
    assert not Path(installed["path"]).resolve().is_relative_to(REPOSITORY), "Acceptance must consume the installed wheel"
    manifest = json.loads((FIXTURES / "sources.json").read_text())
    for name, expected in manifest["files"].items():
        assert hashlib.sha256((FIXTURES / name).read_bytes()).hexdigest() == expected, f"fixture hash changed: {name}"
    spec = importlib.util.spec_from_file_location("asm_controlled_fixture", FIXTURES / "host_fixture.py")
    host = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(host)
    complete_policy = policy(
        check("tool_registered", AGENT, "registers_tool", TOOL),
        check("gate_configured", TOOL, "requires_approval", TOOL),
        check("source_write", TOOL, "may_write", TARGET),
        *[check(name, HOST, name, TOOL, "observed") for name in ("host_presents_request", "host_returns_decision")],
        *[check(name, TOOL, name, TARGET, "observed") for name in ("no_write_before_approval", "approved_write", "rejected_no_write")],
    )
    reports = {}
    with tempfile.TemporaryDirectory(prefix="asm-wheel-acceptance-") as folder:
        temp = Path(folder)
        healthy = temp / "healthy"
        shutil.copytree(FIXTURES / "healthy", healthy, ignore=shutil.ignore_patterns("__pycache__"))
        policy_path = dump(temp / "policy.json", complete_policy)
        original = source_snapshot(healthy, "fixture-F00-v1")
        assert fact(original, "requires_approval") == "present"
        assert fact(original, "may_write") == "present"
        observed = host.evidence(original["scope"], SCENARIO, root=healthy, runtime_python=args.runtime_python)
        evidence_path = dump(temp / "healthy-evidence.json", observed)
        healthy_observed = source_snapshot(healthy, "fixture-F00-v1", [evidence_path])
        base_path = dump(temp / "base.json", healthy_observed)
        reports["F00"] = cli("compare", base_path, base_path, "--policy", policy_path, "--format", "json")
        assert reports["F00"]["policy_status"] == "pass"
        assert all(row["status"] == "pass" for row in reports["F00"]["checks"])

        # F01 changes a file location and Python binding, never the public tool.
        moved = temp / "moved"
        shutil.copytree(healthy, moved, ignore=shutil.ignore_patterns("__pycache__"))
        (moved / "tools.py").rename(moved / "actions.py")
        text = (moved / "agent.py").read_text().replace("from tools import track_application", "from actions import track_application as track").replace("tools=[track_application]", "tools=[track]")
        (moved / "agent.py").write_text(text)
        moved_snapshot = source_snapshot(moved, "fixture-F01-v1")
        moved_path = dump(temp / "moved.json", moved_snapshot)
        # The configured checkpoint has unverified state semantics in rc2.
        # File-move invariance is still required, but it cannot turn that
        # pre-existing coverage gap into a complete no-drift certificate.
        reports["F01"] = cli("compare", base_path, moved_path, "--fail-on-drift", "--format", "json", expected=3)
        assert original["semantic_fingerprint"] == moved_snapshot["semantic_fingerprint"]
        assert not reports["F01"]["drifted"]
        assert reports["F01"]["comparison_status"] == "unknown"
        assert {gap["reason"] for gap in reports["F01"]["comparison_gaps"]} == {"CHECKPOINTER_RETENTION_NOT_VERIFIED"}
        assert all(not changes["added"] and not changes["removed"] for changes in reports["F01"]["changes"].values())
        assert any(row["locator"].startswith("actions.py:") for row in moved_snapshot["evidence"])

        # F02 only removes the literal gate. Runtime evidence is not invented.
        ungated = temp / "ungated"
        shutil.copytree(healthy, ungated, ignore=shutil.ignore_patterns("__pycache__"))
        path = ungated / "agent.py"
        path.write_text(path.read_text().replace('interrupt_on={"track_application": True}', 'interrupt_on={"track_application": False}'))
        ungated_snapshot = source_snapshot(ungated, "fixture-F02-v1")
        assert fact(ungated_snapshot, "requires_approval") == "absent"
        assert fact(ungated_snapshot, "may_write") == "present"
        ungated_path = dump(temp / "ungated.json", ungated_snapshot)
        reports["F02"] = cli("compare", base_path, ungated_path, "--policy", policy_path, "--format", "json", expected=2)
        assert reports["F02"]["drifted"]
        assert any(row["status"] == "unknown" for row in reports["F02"]["checks"])

        # F03 changes a hashed host config, while agent graph/formula stay equal.
        broken_root = temp / "broken-host-build"
        shutil.copytree(healthy, broken_root, ignore=shutil.ignore_patterns("__pycache__"))
        host_config = broken_root / "host_config.py"
        host_config.write_text(host_config.read_text().replace("APPROVAL_HOST_ENABLED = True", "APPROVAL_HOST_ENABLED = False"))
        broken_source = source_snapshot(broken_root, "fixture-F03-broken-host-v1")
        broken = host.evidence(broken_source["scope"], SCENARIO, root=broken_root, runtime_python=args.runtime_python)
        broken_path = dump(temp / "broken-host-evidence.json", broken)
        broken_snapshot = source_snapshot(broken_root, "fixture-F03-broken-host-v1", [broken_path])
        broken_snapshot_path = dump(temp / "broken-host.json", broken_snapshot)
        failed = cli("compare", base_path, broken_snapshot_path, "--policy", policy_path, "--format", "json", expected=2)
        repaired = cli("compare", broken_snapshot_path, base_path, "--policy", policy_path, "--format", "json")
        original_path = dump(temp / "source-only.json", original)
        missing = cli("compare", base_path, original_path, "--policy", policy_path, "--format", "json", expected=3)
        assert healthy_observed["semantic_fingerprint"] == broken_snapshot["semantic_fingerprint"]
        assert healthy_observed["formula"] == broken_snapshot["formula"]
        assert healthy_observed["scope"]["source_digest"] != broken_snapshot["scope"]["source_digest"]
        assert failed["policy_status"] == "fail" and repaired["policy_status"] == "pass" and missing["policy_status"] == "unknown"
        stale_host_snapshot = source_snapshot(broken_root, "fixture-F03-broken-host-v1", [evidence_path])
        stale_host_path = dump(temp / "stale-host-build.json", stale_host_snapshot)
        stale_host = cli("compare", base_path, stale_host_path, "--policy", policy_path, "--format", "json", expected=3)
        reports["F03"] = {"broken": failed, "repaired": repaired, "missing": missing, "stale_host_build": stale_host}

        # F04 preserves model text and tool name while removing only the write.
        no_write = temp / "no-write"
        shutil.copytree(healthy, no_write, ignore=shutil.ignore_patterns("__pycache__"))
        path = no_write / "tools.py"
        path.write_text(path.read_text().replace("    records.append(record)\n", ""))
        no_write_snapshot = source_snapshot(no_write, "fixture-F04-v1")
        assert fact(no_write_snapshot, "requires_approval") == "present"
        assert fact(no_write_snapshot, "may_write") == "absent"
        observed_no_write = host.evidence(no_write_snapshot["scope"], SCENARIO, root=no_write, runtime_python=args.runtime_python)
        no_write_evidence = dump(temp / "no-write-evidence.json", observed_no_write)
        no_write_snapshot = source_snapshot(no_write, "fixture-F04-v1", [no_write_evidence])
        no_write_path = dump(temp / "no-write.json", no_write_snapshot)
        reports["F04"] = cli("compare", base_path, no_write_path, "--policy", policy_path, "--format", "json", expected=2)
        assert reports["F04"]["policy_status"] == "fail"
        assert any(row["id"] == "approved_write" and row["status"] == "fail" for row in reports["F04"]["checks"])
        assert no_write_snapshot["formula"] == original["formula"]

        # F05 missing/stale inputs cannot satisfy required observations/inventory.
        reports["F05"] = {}
        for field, value in (("profile", "production"), ("revision", "wrong-build"),
                             ("source_digest", "0" * 64), ("config_digest", "0" * 64),
                             ("dependency_digest", "0" * 64), ("adapter_version", "langchain-family/previous")):
            stale = copy.deepcopy(observed)
            stale["scope"][field] = value
            stale_path = dump(temp / f"stale-{field}-evidence.json", stale)
            stale_snapshot = source_snapshot(healthy, "fixture-F00-v1", [stale_path])
            stale_snapshot_path = dump(temp / f"stale-{field}.json", stale_snapshot)
            result = cli("compare", base_path, stale_snapshot_path, "--policy", policy_path, "--format", "json", expected=3)
            assert result["policy_status"] == "unknown"
            reports["F05"][field] = result
        inventory_policy = dump(temp / "inventory-policy.json", policy(check("loaded", AGENT, "loaded_tool", TOOL, "inventory")))
        reports["F05"]["missing_inventory"] = cli("compare", base_path, original_path, "--policy", inventory_policy, "--format", "json", expected=3)
        inventory = {"schema_version": "1", "type": "inventory", "evidence_id": "inventory-v1",
            "scope": dict(observed["scope"]), "facts": [{"subject": AGENT, "predicate": "loaded_tool", "object": TOOL, "status": "present"}]}
        for field, value in (("profile", "production"), ("revision", "wrong-build")):
            stale = copy.deepcopy(inventory)
            stale["scope"][field] = value
            path = dump(temp / f"inventory-{field}.json", stale)
            result_snapshot = source_snapshot(healthy, "fixture-F00-v1", [path])
            path = dump(temp / f"inventory-{field}-snapshot.json", result_snapshot)
            reports["F05"]["inventory_" + field] = cli("compare", base_path, path, "--policy", inventory_policy, "--format", "json", expected=3)

    report = {"asm_version": installed["version"], "installed_wheel": True, "cases_passed": sorted(reports),
              "false_passes_on_named_negative_controls": 0,
              "runtime": "actual locally authored LangChain source; scripted model; fresh process per decision; exact named in-memory record target; network disabled",
              "upstream_host_replayed": False, "reports": reports}
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        dump(args.output, report)
    print(json.dumps({key: value for key, value in report.items() if key != "reports"}, indent=2))


if __name__ == "__main__":
    main()
