"""Explicit, read-only evaluation of pinned public projects with installed ASM.

This is a manual runner, not a pytest/network test. With --source it reads the
pinned git object locally; otherwise the explicit invocation fetches that one
public revision. It never imports or executes upstream application Python.
The initial source oracle is written before any analyzer invocation.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path


REPOSITORY = "AldazRafa/intern-agent"
REVISION = "2df2d3c97f2820c029515d66f6aff353c97d63eb"
SOURCE = Path("backend/app/agents/orchestrator.py")
GATE = '            HumanInTheLoopMiddleware(interrupt_on={"track_application": {"allowed_decisions": ["approve", "reject"]}}),\n'
WRITE = '    APPLICATIONS.write_text(json.dumps(rows, indent=2), encoding="utf-8")\n'
APP = "internagent"
OWNER = APP + ":copilot"
TOOL = OWNER + ":tool:track_application"
TARGET = APP + ":target:application_record"
MODULES = ["asm.cli", "asm.snapshot.source", "asm.snapshot.model", "asm.snapshot.compare",
           "asm.snapshot.evidence", "asm.snapshot.config", "asm.extraction.references"]


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def command(*args, cwd=None):
    return subprocess.run(list(map(str, args)), cwd=cwd, capture_output=True, check=True, timeout=120)


def export_source(repository, root, revision=REVISION):
    """Export tracked files, preserving only links to existing in-root targets."""
    actual = command("git", "-C", repository, "rev-parse", revision + "^{commit}").stdout.decode().strip()
    if actual != revision:
        raise ValueError("public source revision mismatch")
    blob = command("git", "-C", repository, "archive", "--format=tar", revision).stdout
    root.mkdir()
    with tarfile.open(fileobj=io.BytesIO(blob)) as archive:
        links = []
        for member in archive.getmembers():
            target = root / member.name
            if not target.resolve().is_relative_to(root.resolve()):
                raise ValueError("public archive has an out-of-root member")
            if member.isdir():
                target.mkdir(parents=True, exist_ok=True)
            elif member.isfile():
                target.parent.mkdir(parents=True, exist_ok=True)
                stream = archive.extractfile(member)
                target.write_bytes(stream.read())
            elif member.issym():
                links.append((target, member.linkname))
            else:
                raise ValueError("unsupported public archive member")
        # Defer links until regular files exist, so extraction never traverses
        # an archive-supplied link while writing another member.
        for target, linkname in links:
            destination = (target.parent / linkname).resolve()
            if not destination.is_relative_to(root.resolve()) or not destination.exists():
                raise ValueError("public archive link is outside the root or unresolved")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.symlink_to(linkname, target_is_directory=destination.is_dir())


def probe(python):
    script = """
import hashlib,importlib,importlib.metadata,json,pathlib
from asm.snapshot.model import ADAPTER_VERSION
names = %r
hashes={}
for name in names:
    module=importlib.import_module(name)
    hashes[name]=hashlib.sha256(pathlib.Path(module.__file__).read_bytes()).hexdigest()
print(json.dumps({'version':importlib.metadata.version('agentic-structural-model'),
                 'adapter_version':ADAPTER_VERSION,'analyzer_module_sha256':hashes}))
""" % MODULES
    return json.loads(command(python, "-I", "-c", script).stdout)


def normalize(value, workspace, python):
    if isinstance(value, str):
        return value.replace(str(workspace), "<evaluation>").replace(str(python), "<installed-python>")
    if isinstance(value, list):
        return [normalize(item, workspace, python) for item in value]
    if isinstance(value, dict):
        return {key: normalize(item, workspace, python) for key, item in value.items()}
    return value


def run_cli(python, args, name, output, workspace):
    process = subprocess.run([str(python), "-I", "-m", "asm.cli", *map(str, args)],
                             cwd=workspace, capture_output=True, text=True, timeout=60)
    receipt = {"command": ["<installed-python>", "-I", "-m", "asm.cli", *map(str, args)],
               "exit_code": process.returncode, "stderr": process.stderr}
    try:
        result = json.loads(process.stdout)
    except json.JSONDecodeError:
        result = None
        receipt["stdout"] = process.stdout
    dump(output / (name + ".command.json"), normalize(receipt, workspace, python))
    if result is not None:
        dump(output / (name + ".json"), normalize(result, workspace, python))
    return result, process.returncode


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", choices=["internagent", "kagent"], default="internagent")
    parser.add_argument("--asm-python", type=Path, default=Path(sys.executable), help="interpreter containing the installed ASM candidate")
    parser.add_argument("--source", type=Path, help="optional local git repository containing the exact pinned commit; no fetch")
    parser.add_argument("--output", type=Path, required=True, help="new report directory, preserved separately for each candidate")
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise SystemExit("Use an empty output directory to preserve earlier candidate results.")
    output.mkdir(parents=True, exist_ok=True)
    # Preserve a virtualenv interpreter symlink so its pyvenv.cfg is honored.
    python = args.asm_python.absolute()
    analyzer = probe(python)
    if args.project == "kagent":
        from public_kagent_evaluation import evaluate_kagent
        evaluate_kagent(args, output, python, analyzer)
        return
    policy = {"schema_version": "1", "checks": [
        {"id": "track_tool_registered", "subject": OWNER, "predicate": "registers_tool", "object": TOOL, "kind": "declared"},
        {"id": "approval_configured", "subject": TOOL, "predicate": "requires_approval", "object": TOOL, "kind": "declared"},
        {"id": "record_write_source", "subject": TOOL, "predicate": "may_write", "object": TARGET, "kind": "declared"},
    ]}
    with tempfile.TemporaryDirectory(prefix="asm-public-evaluation-") as directory:
        workspace = Path(directory)
        repository = args.source.resolve() if args.source else workspace / "repository.git"
        if not args.source:
            command("git", "init", "--bare", repository)
            command("git", "-C", repository, "fetch", "--depth", "1", "https://github.com/" + REPOSITORY + ".git", REVISION)
        original = workspace / "original"
        export_source(repository, original)
        source = (original / SOURCE).read_text(encoding="utf-8")
        if source.count(GATE) != 1 or source.count(WRITE) != 1:
            raise ValueError("pinned public controls no longer match the independently specified source")
        oracle = {
            "project": REPOSITORY, "revision": REVISION, "written_before_analyzer_invocations": True,
            "primary_entry": "app/agents/orchestrator.py:agent", "secondary_entry": "app/agents/orchestrator.py:build_agent",
            "manual_source_findings": {"agent_calls_build_agent": True, "factory_returns_create_agent": True,
                "track_application_is_explicitly_registered": True, "literal_HITL_gate_is_configured": True,
                "direct_APPLICATIONS_write_text_call_exists": True},
            "controls": {"remove-gate": "Remove exactly one HumanInTheLoopMiddleware entry; keep tool and write.",
                         "remove-write": "Remove exactly one APPLICATIONS.write_text operation; keep tool and gate."},
            "scope": "Static source configuration and direct named-target operation; no runtime outcomes or universal enforcement claims.",
        }
        dump(output / "oracle-before-run.json", oracle)
        roots = {"original": original}
        for name, operation in (("remove-gate", GATE), ("remove-write", WRITE)):
            root = workspace / name
            shutil.copytree(original, root)
            (root / SOURCE).write_text(source.replace(operation, ""), encoding="utf-8")
            roots[name] = root
        provenance_paths = [SOURCE, Path("backend/app/agents/middleware.py"), Path("backend/app/agents/mcp_tools.py"),
                            Path("backend/app/guardrails/tool_guard.py"), Path("backend/tests/test_orchestrator.py"),
                            Path("requirements.txt"), Path("pyproject.toml")]
        provenance = {"project": REPOSITORY, "revision": REVISION, "analyzer": analyzer,
            "source_files": [{"path": path.as_posix(), "sha256": hashlib.sha256((original / path).read_bytes()).hexdigest(),
                              "url": f"https://github.com/{REPOSITORY}/blob/{REVISION}/{path.as_posix()}"} for path in provenance_paths],
            "control_orchestrator_sha256": {name: hashlib.sha256((root / SOURCE).read_bytes()).hexdigest() for name, root in roots.items()},
            "application_python_executed": False, "scope_note": "Selected Python source root is backend. Runtime requirements at repository root are separately hashed here; no target dependencies were installed or observed."}
        dump(output / "provenance.json", provenance)
        policy_path = workspace / "policy.json"; dump(policy_path, policy); dump(output / "policy.json", policy)
        snapshots = {}; comparisons = {}; legacy = {}
        for entry in ("agent", "build_agent"):
            config = {"schema_version": "1", "application": {"id": APP, "profile": "pinned-source",
                       "entrypoints": {"copilot": "app/agents/orchestrator.py:" + entry}},
                      "targets": {"application_record": {"symbol": "app/agents/orchestrator.py:APPLICATIONS", "kind": "application_record"}},
                      "host": {"id": "python-host"}}
            config_path = workspace / ("config-" + entry + ".json"); dump(config_path, config); dump(output / config_path.name, config)
            for variant, root in roots.items():
                name = entry + "-" + variant
                snapshot, code = run_cli(python, ["snapshot", "--root", root / "backend", "--config", config_path,
                    "--revision", REVISION + ("" if variant == "original" else "+local-" + variant)], name, output, workspace)
                if code != 0 or snapshot is None:
                    raise ValueError("snapshot did not produce a reviewable report; see command receipt")
                snapshots[name] = snapshot
                dump(workspace / (name + ".json"), snapshot)
            for variant in ("remove-gate", "remove-write"):
                name = entry + "-compare-" + variant
                comparison, code = run_cli(python, ["compare", workspace / (entry + "-original.json"),
                    workspace / (entry + "-" + variant + ".json"), "--policy", policy_path, "--fail-on-drift", "--format", "json"], name, output, workspace)
                comparisons[name] = {"exit_code": code, "policy_status": (comparison or {}).get("policy_status"),
                                     "comparison_status": (comparison or {}).get("comparison_status"), "drifted": (comparison or {}).get("drifted")}
        for variant, root in roots.items():
            result, code = run_cli(python, ["extract", root / SOURCE, "--root", root / "backend", "--format", "json"], "legacy-" + variant, output, workspace)
            legacy[variant] = {"exit_code": code, "formulas": {key: value["formula"] for key, value in (result or {}).get("composites", {}).items()},
                               "complete": (result or {}).get("coverage", {}).get("complete")}
        scored = []
        for variant in roots:
            selected = snapshots["agent-" + variant]
            for check in policy["checks"]:
                expected = "absent" if ((variant == "remove-gate" and check["predicate"] == "requires_approval") or
                                       (variant == "remove-write" and check["predicate"] == "may_write")) else "present"
                found = {row["status"] for row in selected["facts"] if all(row.get(k) == check[k] for k in ("subject", "predicate", "object", "kind"))}
                actual = next(iter(found)) if len(found) == 1 else "unknown"
                scored.append({"variant": variant, "claim": check["id"], "expected_source_fact": expected,
                               "actual": actual, "score": "unknown" if actual == "unknown" else "correct" if actual == expected else "wrong"})
        primary = snapshots["agent-original"]
        summary = {"project": REPOSITORY, "revision": REVISION, "analyzer": analyzer,
                   "primary_entry": "agent", "secondary_entry": "build_agent", "controlled_variants": 3,
                   "primary_source_claims": len(scored), "claim_counts": {name: sum(row["score"] == name for row in scored) for name in ("correct", "wrong", "unknown")},
                   "primary_original_facts": len(primary["facts"]), "primary_original_frameworks": primary["scope"]["frameworks"],
                   "primary_original_diagnostics": primary["coverage"], "comparisons": comparisons, "legacy": legacy,
                   "source_claim_scores": scored,
                   "application_python_executed": False,
                   "limit": "One development project and local controls, not a held-out benchmark or a runtime safety evaluation."}
        dump(output / "summary.json", normalize(summary, workspace, python))
        print(json.dumps({key: summary[key] for key in ("project", "primary_source_claims", "claim_counts", "primary_original_facts", "comparisons")}, indent=2))


if __name__ == "__main__":
    main()
