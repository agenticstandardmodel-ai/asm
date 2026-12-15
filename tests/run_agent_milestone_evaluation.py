"""Replay the pinned development corpus and check independently stated claims.

The runner imports only ASM in its installed consumer. Application source is
exported from Git; target Python and its dependencies are never executed.
These known development cases are not a held-out accuracy estimate.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "tests/fixtures/agent_projects_manifest.json"
ORACLE = ROOT / "tests/fixtures/agent_milestone_oracle.json"


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def references(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if key.endswith("evidence_ids"):
                yield from child
            else:
                yield from references(child)
    elif isinstance(value, list):
        for child in value:
            yield from references(child)


def review(project, scope, expected, raw, source):
    definitions = raw["definitions"]
    composites = [composite for definition in definitions for composite in definition["identity"]["composites"].values()]
    exact = [row for composite in composites for row in composite["metadata"].get("capability_basis", [])
             if row["operation_basis"] == "source_effect"]
    projection = lambda row: (row["tool"], row["operation"], row["substrate"], row["conditional"], row.get("configured_gate", row.get("gate", {}).get("status") == "configured"))
    actual = sorted(projection(row) for row in exact)
    wanted = sorted(projection(row) for row in expected["expected_exact_effects"])
    native = [definition for definition in definitions if "#native" in definition["id"]]
    tool_refs = [row for composite in composites for row in composite["metadata"].get("tool_references", [])]
    resolved = [row for row in tool_refs if row["status"] == "resolved"]
    closures = {(row["binding"]["factory"], row["binding"]["function"]) for row in resolved if "binding" in row}
    evidence_errors = []
    for definition in definitions:
        evidence = {row["id"]: row for row in definition["evidence"]}
        for ref in references(definition):
            if ref not in evidence:
                evidence_errors.append("missing evidence " + ref)
        for row in evidence.values():
            if row["type"] != "source":
                continue
            path, line = row["locator"].rsplit(":", 1)
            file = (source / path).resolve()
            if not file.is_relative_to(source.resolve()) or not file.is_file():
                evidence_errors.append("unreadable source " + path)
                continue
            content = file.read_bytes()
            if hashlib.sha256(content).hexdigest() != row["sha256"] or not 1 <= int(line) <= len(content.splitlines()):
                evidence_errors.append("invalid source witness " + row["locator"])
    checks = {
        "definition_count": len(definitions) == expected["definitions"],
        "native_count": len(native) == expected["native_sites"],
        "source_effects": actual == wanted,
        "no_unjustified_completeness": not any(definition["complete"] for definition in definitions),
        "source_witness_integrity": not evidence_errors,
    }
    if "native_lines" in expected:
        checks["native_sites"] = sorted(definition["line"] for definition in native) == expected["native_lines"]
    if "excluded_workflow_line" in expected:
        checks["ordinary_workflow_not_agent"] = expected["excluded_workflow_line"] not in {definition["line"] for definition in definitions}
    if "resolved_tool_occurrences" in expected:
        checks["resolved_tool_occurrences"] = len(resolved) == expected["resolved_tool_occurrences"]
        checks["resolved_distinct_closures"] = len(closures) == expected["resolved_distinct_callables"]
    if "forbid_source_proven_write" in expected:
        checks["no_fabricated_write"] = not any(row["operation"] == "W_t" for row in exact)
    return {
        "project": project["id"], "repository": project["repository"], "revision": project["revision"],
        "scope": scope["id"], "source": scope["source"], "source_sha256": scope["source_sha256"],
        "definitions": len(definitions), "native_definitions": len(native), "composites": len(composites),
        "complete_definitions": sum(definition["complete"] for definition in definitions),
        "source_proven_effects": len(exact), "resolved_tool_occurrences": len(resolved),
        "distinct_closures": len(closures),
        "heuristic_capability_rows": sum(row["operation_basis"] != "source_effect" for composite in composites for row in composite["metadata"].get("capability_basis", [])),
        "formulas": [{"owner": composite["name"], "formula": composite["formula"]} for composite in composites],
        "exact_effects": exact, "checks": checks, "evidence_errors": sorted(set(evidence_errors)),
        "status": "pass_with_unresolved_coverage" if all(checks.values()) and definitions else "unsupported" if all(checks.values()) else "failed",
        "remaining_coverage": expected["unresolved"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True, help="directory of pinned repositories named by manifest project ID")
    parser.add_argument("--asm-python", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if (output / "summary.json").exists():
        raise SystemExit("Use a new output directory; prior results are immutable.")
    manifest = json.loads(MANIFEST.read_text())
    oracle = json.loads(ORACLE.read_text())
    dump(output / "oracle-before-run.json", oracle)
    expected = {(item["project"], item["scope"]): item for item in oracle["scopes"]}

    def run(project):
        destination = output / project["id"]
        command = [sys.executable, str(ROOT / "tests/run_agent_formula_evaluation.py"),
                   "--project", project["id"], "--source", str(args.source_root.resolve() / project["id"]),
                   "--asm-python", str(args.asm_python.absolute()), "--output", str(destination)]
        result = subprocess.run(command, text=True, capture_output=True)
        if result.returncode:
            dump(output / (project["id"] + "-failure.json"), {"argv": command, "exit_code": result.returncode, "stdout": result.stdout, "stderr": result.stderr})
            return [{"project": project["id"], "status": "failed", "error": result.stderr}]
        rows = []
        for scope in project["scopes"]:
            raw = json.loads((destination / (scope["id"] + ".json")).read_text())
            source = args.source_root.resolve() / project["id"] / project["source_root"]
            rows.append(review(project, scope, expected[project["id"], scope["id"]], raw, source))
        return rows

    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = [row for group in pool.map(run, manifest["projects"]) for row in group]
    summary = {"schema_version": "1", "scope": "underlying_agents", "held_out": False,
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "oracle_sha256": hashlib.sha256(ORACLE.read_bytes()).hexdigest(),
        "target_python_executed": False, "model_calls": 0,
        "rows": rows, "checks_passed": all(row["status"] != "failed" for row in rows)}
    dump(output / "summary.json", summary)
    print(json.dumps({"checks_passed": summary["checks_passed"], "rows": [{key: row.get(key) for key in
        ("project", "scope", "status", "definitions", "composites", "source_proven_effects", "resolved_tool_occurrences")}
        for row in rows]}, indent=2))
    return 0 if summary["checks_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
