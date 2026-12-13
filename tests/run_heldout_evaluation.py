"""Score the frozen F06 labels against an installed ASM wheel, without tuning.

The checkout is read only. This runner never imports the held-out application.
Run with the Python interpreter from an environment containing the built wheel.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def run(args, *, cwd):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True, check=False)


def score(snapshot, manifest):
    owner = "ollama-deep-researcher:research"
    nodes = {n["id"]: n for n in snapshot["nodes"]}
    edges = snapshot["edges"]
    source = manifest["entrypoint"]["path"]
    evidence = {e["id"]: e for e in snapshot["evidence"]}
    graph = nodes.get(owner)
    is_graph = graph is not None and graph["kind"] == "graph" and graph["attributes"].get("framework") == "langgraph"
    compiled_locator = any(e.get("locator") == source + ":298" for e in evidence.values())
    expected_nodes = ["generate_query", "web_research", "summarize_sources", "reflect_on_summary", "finalize_summary"]

    def node_id(name):
        return owner + (":" + name if name in {"__start__", "__end__"} else ":node:" + name)

    def relation(start, end, name):
        return any(e["source"] == start and e["target"] == end and e["relation"] == name for e in edges)

    determinations = [("correct" if is_graph else "unknown", "Selected native graph recovered"),
                      ("correct" if is_graph and compiled_locator else "unknown", "Selected compiled entry has source provenance")]
    for name in expected_nodes:
        present = node_id(name) in nodes and relation(owner, node_id(name), "contains")
        determinations.append(("correct" if present else "unknown", f"Named node {name}"))
    expected_routes = [
        ("__start__", "generate_query"), ("generate_query", "web_research"),
        ("web_research", "summarize_sources"), ("summarize_sources", "reflect_on_summary"),
        ("finalize_summary", "__end__"),
    ]
    for start, end in expected_routes:
        present = relation(node_id(start), node_id(end), "routes_to")
        determinations.append(("correct" if present else "unknown", f"Fixed route {start} to {end}"))
    conditional = [e for e in edges if e["relation"] == "routes_to" and
                   e["source"] == node_id("reflect_on_summary") and
                   e.get("attributes", {}).get("routing") == "conditional"]
    named_router = any(e.get("attributes", {}).get("router") == "route_research" for e in conditional)
    determinations.append(("correct" if named_router else "unknown",
                           "Named conditional relation not established by a line-level diagnostic alone"))
    for target in ("web_research", "finalize_summary"):
        present = any(e["target"] == node_id(target) for e in conditional)
        determinations.append(("correct" if present else "unknown", f"Conditional destination {target}"))
    expected = manifest["expected_structural_claims"]
    if len(determinations) != len(expected) or len(expected) != 15:
        raise ValueError("The frozen evaluation denominator must remain 15")
    claims = [{**label, "determination": status, "review": reason}
              for label, (status, reason) in zip(expected, determinations)]
    allowed_routes = {(node_id(a), node_id(b)) for a, b in expected_routes} | {
        (node_id("reflect_on_summary"), node_id("web_research")),
        (node_id("reflect_on_summary"), node_id("finalize_summary")),
    }
    wrong_routes = [e for e in edges if e["relation"] == "routes_to" and
                    (e["source"], e["target"]) not in allowed_routes]
    unexpected_nodes = [n for n in nodes if n.startswith(owner + ":node:") and
                        n not in {node_id(name) for name in expected_nodes}]
    unsupported_runtime_claims = [f for f in snapshot["facts"] if f["kind"] in {"observed", "inventory"}]
    return claims, wrong_routes, unexpected_nodes, unsupported_runtime_claims


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--label", default="independent-evaluation")
    args = parser.parse_args()
    checkout = args.checkout.resolve(strict=True)
    manifest = json.loads((Path(__file__).parent / "fixtures/heldout_manifest.json").read_text())
    head = run(["git", "rev-parse", "HEAD"], cwd=checkout)
    if head.returncode or head.stdout.strip() != manifest["selection"]["revision"]:
        raise SystemExit("Held-out checkout is not at the frozen revision")
    for relative, expected in manifest["sha256"].items():
        actual = hashlib.sha256((checkout / relative).read_bytes()).hexdigest()
        if actual != expected:
            raise SystemExit(f"Frozen input hash changed: {relative}")
    config = {
        "schema_version": "1",
        "application": {"id": "ollama-deep-researcher", "profile": "source-only",
                        "entrypoints": {"research": manifest["entrypoint"]["path"] + ":" + manifest["entrypoint"]["symbol"]}},
    }
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="asm-heldout-run-") as directory:
        working = Path(directory)
        config_path = working / "asm.json"
        config_path.write_text(json.dumps(config))
        cmd = [sys.executable, "-I", "-m", "asm.cli"]
        extracted = run([*cmd, "snapshot", "--root", str(checkout), "--config", str(config_path),
                         "--revision", manifest["selection"]["revision"]], cwd=working)
        if extracted.returncode:
            raise SystemExit(f"Snapshot command failed with exit {extracted.returncode}: {extracted.stderr}")
        snapshot = json.loads(extracted.stdout)
        snapshot_path = output / "snapshot.json"
        snapshot_path.write_text(extracted.stdout, encoding="utf-8")
        compared = run([*cmd, "compare", str(snapshot_path), str(snapshot_path),
                        "--fail-on-drift", "--format", "json"], cwd=working)
        if compared.returncode not in {0, 2, 3}:
            raise SystemExit(f"Comparison failed: {compared.stderr}")
        comparison = json.loads(compared.stdout)
        (output / "comparison.json").write_text(compared.stdout, encoding="utf-8")
        package = run([sys.executable, "-I", "-c",
            "import asm,importlib.metadata as m,hashlib,json; from pathlib import Path; "
            "p=Path(asm.__file__).parent; print(json.dumps({'version':m.version('agentic-structural-model'),"
            "'module_hashes':{n:hashlib.sha256((p/'snapshot'/n).read_bytes()).hexdigest() for n in "
            "['source.py','model.py','compare.py','evidence.py']}}))"], cwd=working)
        if package.returncode:
            raise SystemExit(package.stderr)
    claims, wrong_routes, wrong_nodes, runtime_claims = score(snapshot, manifest)
    report = {
        "schema_version": "1", "case_id": "F06", "evaluation_label": args.label,
        "repository": manifest["selection"]["repository"], "revision": manifest["selection"]["revision"],
        "input_sha256": manifest["sha256"], "analyzer": json.loads(package.stdout),
        "metrics": {"total_applications": 1, "recognized_applications": int("langgraph" in snapshot["scope"]["frameworks"]),
                    "eligible_structural_claims": 15,
                    "correct_determinations": sum(c["determination"] == "correct" for c in claims),
                    "wrong_determinations": sum(c["determination"] == "wrong" for c in claims),
                    "unknown_determinations": sum(c["determination"] == "unknown" for c in claims),
                    "additional_wrong_topology_claims": len(wrong_routes) + len(wrong_nodes),
                    "unsupported_runtime_claims": len(runtime_claims),
                    "known_failing_requirements": 0, "false_passes_on_known_failures": None},
        "claims": claims, "unexpected_routes": wrong_routes, "unexpected_nodes": wrong_nodes,
        "unsupported_runtime_claims": runtime_claims, "coverage": snapshot["coverage"],
        "self_comparison": {"exit_code": compared.returncode, "status": comparison["comparison_status"],
                            "policy_status": comparison["policy_status"], "drifted": comparison["drifted"]},
        "semantic_fingerprint": snapshot["semantic_fingerprint"],
        "limits": ["One whole-project holdout does not establish ecosystem-wide support",
                   "The held-out project was never imported or executed",
                   "Source-only evaluation has no failing approval-scenario denominator",
                   "A diagnostic alone is not scored as a recovered named graph relationship"],
    }
    (output / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"metrics": report["metrics"], "self_comparison": report["self_comparison"]}, indent=2))
    if wrong_routes or wrong_nodes or runtime_claims:
        raise SystemExit(2)
    if report["metrics"]["unknown_determinations"] and compared.returncode == 0:
        raise SystemExit("Required comparison falsely passed with unresolved structural claims")


if __name__ == "__main__":
    main()
