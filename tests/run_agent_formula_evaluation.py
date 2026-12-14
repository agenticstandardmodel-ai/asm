"""Reproduce per-agent formula measurements on pinned public source files.

Manual source-only runner. It exports the pinned Git revision and invokes an
installed ASM wheel in isolated mode. Target Python is never imported or run.
The frozen manifest describes source constructor sites, not deployed instances
or the number of agents in unsupported custom architectures. Formula counts
are coverage measurements, never automatic correctness or safety scores.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import tempfile

from run_public_project_evaluation import command, dump, export_source, run_cli


PROJECT_ROOT = Path(__file__).resolve().parent.parent
MANIFEST = PROJECT_ROOT / "tests/fixtures/agent_projects_manifest.json"


def probe(python):
    script = """
import hashlib,importlib,importlib.util,importlib.metadata,json,pathlib
names=['asm.agents','asm.cli','asm.snapshot.source','asm.snapshot.model',
       'asm.extraction.references','asm.extraction.adapters.common',
       'asm.extraction.capability','asm.formula','asm.elements','asm.identity',
       'asm.boundary','asm.graph','asm.source_effects','asm.tool_bindings',
       'asm.configuration','asm.native','asm.equivalence']
names=[name for name in names if importlib.util.find_spec(name) is not None]
hashes={name:hashlib.sha256(pathlib.Path(importlib.import_module(name).__file__).read_bytes()).hexdigest()
        for name in names}
print(json.dumps({'version':importlib.metadata.version('agentic-structural-model'),
                 'analyzer_module_sha256':hashes}))
"""
    return json.loads(command(python, "-I", "-c", script).stdout)


def summarize(scope, result, exit_code):
    definitions = result["definitions"]
    expected = {(row["qualname"], row["line"])
                for row in scope["declared_standard_constructor_sites"]}
    found = {(row["qualname"], row["line"]) for row in definitions}
    rows = []
    for definition in definitions:
        identity = definition["identity"]
        rows.append({
            "id": definition["id"],
            "qualname": definition["qualname"],
            "line": definition["line"],
            "constructor": definition["constructor"],
            "formula_status": definition["formula_status"],
            "conditional": definition["conditional"],
            "context": definition["context"],
            "runtime_reachability": definition["runtime_reachability"],
            "complete": identity["coverage"]["complete"],
            "formulas": {name: composite["formula"]
                         for name, composite in identity["composites"].items()},
            "composites": identity["composites"],
            "delegations": identity["delegations"],
            "diagnostics": identity["coverage"]["diagnostics"],
        })
    return {
        "scope": scope["id"],
        "source": scope["source"],
        "source_sha256": scope["source_sha256"],
        "interpretation": scope["interpretation"],
        "source_constructor_sites_expected": len(expected),
        "source_constructor_sites_found": len(expected & found),
        "missing_standard_sites": [dict(qualname=q, line=line) for q, line in sorted(expected - found)],
        "unreviewed_extra_sites": [dict(qualname=q, line=line) for q, line in sorted(found - expected)],
        "top_level_definitions": len(definitions),
        "composite_formulas": sum(len(row["formulas"]) for row in rows),
        "delegation_relations": sum(len(row["delegations"]) for row in rows),
        "core_only_definitions": sum(row["formula_status"] == "core_only" for row in rows),
        "definitions_with_additional_structure": sum(row["formula_status"] != "core_only" for row in rows),
        "complete_definitions": sum(row["complete"] for row in rows),
        "exit_code": exit_code,
        "coverage": result["coverage"],
        "definitions": rows,
        "unsupported_managed_root_sites": scope.get("unsupported_managed_root_sites", []),
        "manual_agent_count": scope["manual_agent_count"],
        "explicit_child_spec_sites": scope["explicit_child_spec_sites"],
        "expected_child_names": scope.get("expected_child_names", []),
        "explicit_registrations_by_owner": scope.get("explicit_registrations_by_owner"),
        "capability_correctness": "requires_source_review",
    }


def main():
    manifest_bytes = MANIFEST.read_bytes()
    manifest = json.loads(manifest_bytes)
    projects = {item["id"]: item for item in manifest["projects"]}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", choices=sorted(projects), required=True)
    parser.add_argument("--source", type=Path, help="local Git repository containing the exact pinned revision; otherwise fetch it")
    parser.add_argument("--asm-python", type=Path, default=Path(sys.executable), help="interpreter with the installed candidate wheel")
    parser.add_argument("--output", type=Path, required=True, help="new report directory; earlier output is never overwritten")
    args = parser.parse_args()
    project = projects[args.project]
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit("Use an empty output directory; earlier measurements must remain intact.")
    output.mkdir(parents=True, exist_ok=True)
    dump(output / "selection-before-run.json", project)
    python = args.asm_python.absolute()
    analyzer = probe(python)
    dump(output / "analyzer.json", analyzer)
    results = []
    with tempfile.TemporaryDirectory(prefix="asm-agent-formulas-") as directory:
        workspace = Path(directory)
        repository = args.source.resolve() if args.source else workspace / "repository.git"
        if not args.source:
            command("git", "init", "--bare", repository)
            command("git", "-C", repository, "fetch", "--depth", "1",
                    "https://github.com/" + project["repository"] + ".git", project["revision"])
        source = workspace / "source"
        export_source(repository, source, project["revision"])
        root = (source / project["source_root"]).resolve(strict=True)
        if not root.is_relative_to(source):
            raise ValueError("selected source root is outside the pinned checkout")
        for scope in project["scopes"]:
            target = (root / scope["source"]).resolve(strict=True)
            if not target.is_relative_to(root):
                raise ValueError("source selection is outside the source root")
            if hashlib.sha256(target.read_bytes()).hexdigest() != scope["source_sha256"]:
                raise ValueError("pinned source hash mismatch: " + scope["source"])
            result, exit_code = run_cli(python, ["agents", target, "--root", root,
                "--format", "json", "--fail-on-incomplete"], scope["id"], output, workspace)
            if result is None or exit_code not in {0, 1, 3}:
                raise ValueError("agent analysis failed; the command receipt is preserved")
            results.append(summarize(scope, result, exit_code))
    report = {
        "schema_version": "1", "scope": "source_agent_definitions",
        "repository": project["repository"], "revision": project["revision"],
        "manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "analyzer": analyzer, "scopes": results,
        "target_python_executed": False, "target_dependencies_installed": False,
        "runtime_reachability": "not_assessed",
        "independent_capability_review_required": True,
        "limitations": manifest["evaluation_rules"],
    }
    dump(output / "result.json", report)
    print(json.dumps({"repository": project["repository"], "scopes": [
        {key: row[key] for key in ("scope", "source_constructor_sites_expected",
            "source_constructor_sites_found", "top_level_definitions", "composite_formulas",
            "core_only_definitions", "definitions_with_additional_structure", "complete_definitions", "exit_code")}
        for row in results]}, indent=2))


if __name__ == "__main__":
    main()
