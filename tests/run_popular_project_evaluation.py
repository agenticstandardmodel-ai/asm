"""Reproduce pinned popular-application measurements without running the apps.

This is an explicit manual runner, not a network-dependent pytest test. The
source labels were frozen before the first rc2 run. Missing structure is unknown.
Unchanged reviewed assertions retain their manual score; new assertions require
review and are never awarded an automatic passing score.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from run_public_project_evaluation import command, dump, export_source, probe, run_cli


PROJECT_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = PROJECT_ROOT / "tests/fixtures/popular_projects_manifest.json"


def repository_file(relative):
    path = (PROJECT_ROOT / relative).resolve(strict=True)
    if not path.is_relative_to(PROJECT_ROOT):
        raise ValueError("manifest path is outside the ASM repository")
    return path


def subset(row, expected):
    return isinstance(row, dict) and all(
        key in row and (subset(row[key], value) if isinstance(value, dict) else row[key] == value)
        for key, value in expected.items()
    )


def condition_matches(snapshot, condition):
    if "evidence_for" in condition:
        query = condition["evidence_for"]
        identifiers = {identifier for row in snapshot[query["collection"]]
                       if subset(row, query["match"]) for identifier in row.get("evidence_ids", [])}
        return any(row["id"] in identifiers and row.get("locator") == query["locator"]
                   for row in snapshot["evidence"])
    return any(subset(row, condition["match"]) for row in snapshot[condition["collection"]])


def assertions(snapshot):
    """Compare reviewed claims without build-scoped metadata or coverage labels.

    Coverage is retained and checked separately. In particular, changing an
    unsupported area from complete to unknown does not invent new assertions.
    """
    collections = {}
    for name, fields in (("nodes", ("id", "kind", "attributes")),
                         ("edges", ("source", "target", "relation", "attributes")),
                         ("facts", ("subject", "predicate", "object", "kind", "status", "scenario_id"))):
        rows = [{key: row[key] for key in fields if key in row} for row in snapshot[name]]
        collections[name] = sorted(rows, key=lambda row: json.dumps(row, sort_keys=True))
    collections["formula"] = snapshot["formula"]
    return collections


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    projects = {item["id"]: item for item in manifest["projects"]}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", choices=sorted(projects), required=True)
    parser.add_argument("--source", type=Path, help="local git repository containing the exact pinned commit; otherwise fetch that public commit")
    parser.add_argument("--asm-python", type=Path, default=Path(sys.executable), help="interpreter with an installed ASM wheel")
    parser.add_argument("--output", type=Path, required=True, help="new report directory")
    args = parser.parse_args()
    project = projects[args.project]
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit("Use an empty directory; earlier measurements must remain intact.")
    output.mkdir(parents=True, exist_ok=True)
    oracle_path = repository_file(project["oracle"]["path"])
    oracle_bytes = oracle_path.read_bytes()
    if hashlib.sha256(oracle_bytes).hexdigest() != project["oracle"]["sha256"]:
        raise SystemExit("Frozen source oracle has changed.")
    oracle = json.loads(oracle_bytes)
    (output / "oracle-before-run.json").write_bytes(oracle_bytes)
    dump(output / "selection.json", project)
    python = args.asm_python.absolute()  # Do not resolve away a virtualenv symlink.
    analyzer = probe(python)
    dump(output / "analyzer.json", analyzer)
    results = []
    review_required = False
    with tempfile.TemporaryDirectory(prefix="asm-popular-project-") as directory:
        workspace = Path(directory)
        repository = args.source.resolve() if args.source else workspace / "repository.git"
        if not args.source:
            command("git", "init", "--bare", repository)
            command("git", "-C", repository, "fetch", "--depth", "1",
                    "https://github.com/" + project["repository"] + ".git", project["revision"])
        source = workspace / "source"
        export_source(repository, source, project["revision"])
        for relative, expected in project["source_sha256"].items():
            actual = hashlib.sha256((source / relative).read_bytes()).hexdigest()
            if actual != expected:
                raise ValueError("pinned source hash mismatch: " + relative)
        root = (source / project["source_root"]).resolve(strict=True)
        if not root.is_relative_to(source):
            raise ValueError("selected source root is outside the pinned checkout")
        for scope in project["scopes"]:
            name = scope["id"]
            config = json.loads(repository_file(scope["config"]).read_text(encoding="utf-8"))
            config_path = workspace / (name + "-config.json")
            dump(config_path, config)
            dump(output / config_path.name, config)
            snapshot, snapshot_code = run_cli(python, ["snapshot", "--root", root,
                "--config", config_path, "--revision", project["revision"]],
                name + "-snapshot", output, workspace)
            if snapshot_code != 0 or snapshot is None:
                raise ValueError("snapshot failed; full command receipt is preserved")
            snapshot_path = workspace / (name + "-snapshot.json")
            dump(snapshot_path, snapshot)
            comparison, compare_code = run_cli(python, ["compare", snapshot_path, snapshot_path,
                "--fail-on-drift", "--format", "json"], name + "-comparison", output, workspace)
            if comparison is None or compare_code not in {0, 2, 3}:
                raise ValueError("comparison failed; full command receipt is preserved")
            baseline = json.loads(repository_file(scope["first_snapshot"]).read_text(encoding="utf-8"))
            same_assertions = assertions(snapshot) == assertions(baseline)
            runtime_claims = [row for row in snapshot["facts"] if row["kind"] in {"inventory", "observed"}]
            if runtime_claims:
                raise ValueError("source-only run emitted unsupported runtime claims")
            claim_scores = None
            counts = None
            if same_assertions:
                counts = scope["reviewed_claim_counts"]
                if scope.get("selector_claims"):
                    claim_scores = [{"id": claim["id"], "claim": claim["claim"],
                        "determination": "correct" if all(condition_matches(snapshot, query)
                                                           for query in claim["all"]) else "unknown"}
                        for claim in oracle["claims"]]
                    counts = {key: sum(row["determination"] == key for row in claim_scores)
                              for key in ("correct", "wrong", "unknown")}
                if counts["unknown"] and (compare_code != 3 or comparison["comparison_status"] != "unknown"):
                    raise ValueError("incomplete application received a non-UNKNOWN blocking result")
            else:
                # This runner cannot certify newly discovered facts. Preserve
                # them for a fresh independent review of the unchanged labels.
                review_required = True
            result = {"scope": name, "entrypoints": config["application"]["entrypoints"],
                "included_in_primary_counts": scope["included_in_primary_counts"],
                "first_reviewed_assertions_reproduced": same_assertions,
                "scoring": "frozen_selectors" if claim_scores is not None else
                           "manual_score_for_identical_reviewed_assertions" if same_assertions else "independent_review_required",
                "claim_counts": counts, "claims": claim_scores, "snapshot_exit_code": snapshot_code,
                "frameworks": snapshot["scope"]["frameworks"], "formula": snapshot["formula"],
                "coverage": snapshot["coverage"], "unsupported_runtime_claims": runtime_claims,
                "self_comparison": {"exit_code": compare_code, "status": comparison["comparison_status"],
                    "policy_status": comparison["policy_status"], "drifted": comparison["drifted"]}}
            results.append(result)
    report = {"schema_version": "1", "project": project["repository"], "revision": project["revision"],
              "framework_classification": project["framework_classification"],
              "oracle_sha256": project["oracle"]["sha256"], "analyzer": analyzer, "scopes": results,
              "independent_review_required": review_required, "application_python_executed": False,
              "target_dependencies_installed": False, "runtime_or_approval_negative_control_denominator": 0,
              "limits": ["Frozen positive source labels are not an ecosystem accuracy estimate",
                         "Exit 0 from snapshot means an artifact was generated, not application validation",
                         "Self-comparison UNKNOWN is not a behavioral test or a failing-policy detection rate",
                         "New assertions require independent review; unchanged labels are never retuned here"]}
    dump(output / "result.json", report)
    print(json.dumps({"project": report["project"], "scopes": [{key: row[key] for key in
        ("scope", "claim_counts", "first_reviewed_assertions_reproduced", "self_comparison")} for row in results]}, indent=2))
    if review_required:
        raise SystemExit(4)


if __name__ == "__main__":
    main()
