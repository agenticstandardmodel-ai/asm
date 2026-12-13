"""Pinned kagent source evaluation used by the explicit public-project runner.

The seventeen manual labels are read unchanged from the first-candidate archive.
No tool behavior, approval or host capability is inferred from its name.
"""

from __future__ import annotations

import ast
import hashlib
import json
import tempfile
from pathlib import Path

from run_public_project_evaluation import command, dump, export_source, normalize, run_cli


ARCHIVE = Path(__file__).resolve().parents[1] / "docs/validation/public-projects-first/kagent"
GRAPH_FILE = "python/samples/langgraph/hitl-tools/hitl_tools/agent.py"
OWNER = "kagent-hitl-tools:graph"


def score_claims(snapshot, expected, graph_source):
    nodes = {node["id"]: node for node in snapshot["nodes"]}
    evidence = {item["id"]: item for item in snapshot["evidence"]}
    expected_hash = expected["sha256"]["head"][GRAPH_FILE]

    def lines(rows):
        refs = {ref for row in rows for ref in row.get("evidence_ids", [])}
        return {int(item["locator"].rsplit(":", 1)[1]) for ref in refs
                if (item := evidence.get(ref)) and item.get("sha256") == expected_hash
                and item["locator"].startswith(GRAPH_FILE + ":")}

    def edges(source, target, relation):
        return [edge for edge in snapshot["edges"] if edge["source"] == source and edge["target"] == target and edge["relation"] == relation]

    graph = nodes.get(OWNER, {})
    agent = nodes.get(OWNER + ":node:agent", {})
    tools = nodes.get(OWNER + ":node:tools", {})
    all_source_lines = {int(item["locator"].rsplit(":", 1)[1]) for item in evidence.values()
                        if item.get("sha256") == expected_hash and item["locator"].startswith(GRAPH_FILE + ":")}
    definitions = {node.name: node.lineno for node in ast.parse(graph_source).body
                   if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
    known = {
        "K01": graph.get("attributes", {}).get("constructor") == "StateGraph" and 167 in lines([graph]),
        "K02": graph.get("kind") == "graph" and 175 in all_source_lines,
        "K03": bool(agent) and definitions["call_model"] in lines([agent]) and 168 in lines(edges(OWNER, agent.get("id"), "contains")),
        "K04": bool(tools) and definitions["run_tools"] in lines([tools]) and 169 in lines(edges(OWNER, tools.get("id"), "contains")),
    }
    for claim, source, target, line, condition in [
        ("K05", OWNER + ":__start__", OWNER + ":node:agent", 171, None),
        ("K06", OWNER + ":node:tools", OWNER + ":node:agent", 173, None),
        ("K07", OWNER + ":node:agent", OWNER + ":node:tools", 172, "tools"),
        ("K08", OWNER + ":node:agent", OWNER + ":__end__", 172, "__end__"),
    ]:
        matches = edges(source, target, "routes_to")
        known[claim] = any(line in lines([edge]) and
            (not edge.get("attributes") if condition is None else
             edge.get("attributes", {}).get("routing") == "conditional" and edge["attributes"].get("condition") == condition)
            for edge in matches)

    # A public tool name alone is insufficient. The selected node, bind_tools
    # line, real function definition and registered-tool fact must be connected.
    for claim, public_name in (("K09", "get_time"), ("K10", "delete_file")):
        known[claim] = False
        for node in nodes.values():
            if node.get("kind") != "tool" or node.get("attributes", {}).get("public_name") != public_name:
                continue
            registrations = edges(OWNER + ":node:agent", node["id"], "registers_tool")
            facts = [fact for fact in snapshot["facts"] if fact.get("subject") == OWNER + ":node:agent" and
                     fact.get("object") == node["id"] and fact.get("predicate") == "registers_tool" and
                     fact.get("kind") == "declared" and fact.get("status") == "present"]
            known[claim] = bool(registrations and facts and
                definitions[public_name] in lines([node]) and 73 in lines([node, *registrations, *facts]) and
                definitions["call_model"] in lines([agent]))
            if known[claim]:
                break
    scores = []
    for claim in expected["claims"]:
        supported = known.get(claim["id"], False)
        scores.append({**claim, "result": "correct" if supported else "unknown",
            "assessment": "Supported typed relationship and pinned source evidence recovered." if supported else
                          "No supported evidence for the complete frozen claim. Names, response text, raw hashes and unrelated inventory are insufficient."})
    return scores


def evaluate_kagent(args, output, python, analyzer):
    expected = json.loads((ARCHIVE / "expected.json").read_text(encoding="utf-8"))
    # Copy the frozen labels before analyzing the selected candidate. No relabeling.
    dump(output / "expected.json", expected)
    revisions = expected["revisions"]
    with tempfile.TemporaryDirectory(prefix="asm-kagent-evaluation-") as directory:
        workspace = Path(directory)
        repository = args.source.resolve() if args.source else workspace / "repository.git"
        if not args.source:
            command("git", "init", "--bare", repository)
            for revision in revisions.values():
                command("git", "-C", repository, "fetch", "--depth", "1", "https://github.com/kagent-dev/kagent.git", revision)
        roots = {}
        for side, revision in revisions.items():
            root = workspace / side
            export_source(repository, root, revision)
            roots[side] = root
            for relative, expected_hash in expected["sha256"][side].items():
                actual = hashlib.sha256((root / relative).read_bytes()).hexdigest()
                if actual != expected_hash:
                    raise ValueError("pinned kagent source hash does not match frozen oracle")
        snapshots = {}; comparisons = {}
        for scope in ("graph", "host", "cli"):
            config = json.loads((ARCHIVE / (scope + "-config.json")).read_text())
            path = workspace / (scope + "-config.json")
            dump(path, config); dump(output / path.name, config)
            for side, revision in revisions.items():
                name = scope + "-" + side + "-snapshot"
                result, code = run_cli(python, ["snapshot", "--root", roots[side], "--config", path,
                    "--revision", revision], name, output, workspace)
                if result is None or code != 0:
                    raise ValueError("kagent snapshot failed to produce a report; inspect command receipt")
                snapshots[scope + "-" + side] = result
                dump(workspace / (name + ".json"), result)
            result, code = run_cli(python, ["compare", workspace / (scope + "-base-snapshot.json"),
                workspace / (scope + "-head-snapshot.json"), "--fail-on-drift", "--format", "json"], scope + "-comparison", output, workspace)
            comparisons[scope] = {"exit_code": code, "comparison_status": (result or {}).get("comparison_status"),
                "policy_status": (result or {}).get("policy_status"), "drifted": (result or {}).get("drifted")}
        scores = score_claims(snapshots["graph-head"], expected, (roots["head"] / GRAPH_FILE).read_text())
        counts = {status: sum(claim["result"] == status for claim in scores) for status in ("correct", "incorrect", "unknown")}
        result = {"project": "kagent-dev/kagent", "analyzer": analyzer, "revisions": revisions,
                  "source_hashes_match_frozen_oracle": True, "source_sha256": expected["sha256"],
                  "selection": expected["selection"], "application_python_executed": False,
                  "upstream_sources_modified": False, "claim_scores": {"total": len(scores), **counts},
                  "claims": scores, "comparisons": comparisons,
                  "limits": expected["limits"], "score_scope": "Seventeen frozen source claims; identical graph base/head is scored once. No runtime outcome or host interoperability observation."}
        dump(output / "result.json", normalize(result, workspace, python))
        print(json.dumps({key: result[key] for key in ("project", "claim_scores", "comparisons")}, indent=2))
