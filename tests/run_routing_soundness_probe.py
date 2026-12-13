"""Reproduce the native LangGraph routing coverage control with installed ASM.

This manual source-only runner never imports the target application or contacts
a network. The base declares a fixed a -> b edge. The head moves that same
destination into Command.goto in node a. An adapter that does not inspect node
results cannot establish that the route disappeared.

Use --expect confirmed only to reproduce the preserved 0.3.0rc2 failure. The
default --expect unknown verifies the corrected coverage behavior.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys


BASE_SOURCE = '''from typing import TypedDict, Literal
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
class State(TypedDict):
    value: int
def a(state: State):
    return {}
def b(state: State):
    return {}
builder = StateGraph(State)
builder.add_node("a", a)
builder.add_node("b", b)
builder.add_edge(START, "a")
builder.add_edge("a", "b")
builder.add_edge("b", END)
graph = builder.compile()
'''

HEAD_SOURCE = BASE_SOURCE.replace(
    "def a(state: State):\n    return {}",
    'def a(state: State) -> Command[Literal["b"]]:\n    return Command(goto="b")',
).replace('builder.add_edge("a", "b")\n', "")

CONFIG = {
    "schema_version": "1",
    "application": {"id": "routing-review", "entrypoints": {"main": "agent.py:graph"}},
}


def dump(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def analyzer_provenance(python: Path, output: Path) -> dict:
    script = """
import hashlib, importlib, importlib.metadata, json
from pathlib import Path
from asm.snapshot.model import ADAPTER_VERSION
names = ['asm.cli', 'asm.snapshot.source', 'asm.snapshot.model',
         'asm.snapshot.compare', 'asm.snapshot.config', 'asm.snapshot.evidence',
         'asm.extraction.references']
modules = {}
for name in names:
    path = Path(importlib.import_module(name).__file__)
    modules[name] = {'path': str(path), 'sha256': hashlib.sha256(path.read_bytes()).hexdigest()}
print(json.dumps({'version': importlib.metadata.version('agentic-structural-model'),
                 'adapter_version': ADAPTER_VERSION, 'modules': modules}))
"""
    process = subprocess.run([str(python), "-I", "-c", script], cwd=output,
                             capture_output=True, text=True, timeout=60)
    (output / "analyzer.stdout.txt").write_text(process.stdout, encoding="utf-8")
    (output / "analyzer.stderr.txt").write_text(process.stderr, encoding="utf-8")
    if process.returncode:
        raise ValueError("Installed ASM provenance probe failed; see analyzer.stderr.txt")
    result = json.loads(process.stdout)
    dump(output / "analyzer.json", result)
    return result


def run_cli(python: Path, output: Path, name: str, args: list) -> tuple[dict | None, int]:
    command = [str(python), "-I", "-m", "asm.cli", *map(str, args)]
    process = subprocess.run(command, cwd=output, capture_output=True, text=True, timeout=60)
    (output / (name + ".stdout.txt")).write_text(process.stdout, encoding="utf-8")
    (output / (name + ".stderr.txt")).write_text(process.stderr, encoding="utf-8")
    dump(output / (name + ".command.json"), {
        "command": command, "cwd": str(output), "exit_code": process.returncode,
    })
    try:
        result = json.loads(process.stdout)
    except json.JSONDecodeError:
        result = None
    if result is not None:
        dump(output / (name + ".json"), result)
    return result, process.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asm-python", type=Path, required=True,
                        help="interpreter containing the installed ASM candidate")
    parser.add_argument("--output", type=Path, required=True, help="new or empty report directory")
    parser.add_argument("--expect", choices=("unknown", "confirmed"), default="unknown")
    args = parser.parse_args()
    output = args.output.absolute()
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        parser.error("Use a new or empty output directory to preserve earlier measurements.")
    output.mkdir(parents=True, exist_ok=True)
    # Do not resolve a virtualenv's interpreter symlink: pyvenv.cfg must apply.
    python = args.asm_python.absolute()
    dump(output / "config.json", CONFIG)
    source_hashes = {}
    for name, source in (("base", BASE_SOURCE), ("head", HEAD_SOURCE)):
        root = output / name
        root.mkdir()
        (root / "agent.py").write_text(source, encoding="utf-8")
        source_hashes[name] = hashlib.sha256(source.encode()).hexdigest()
    dump(output / "expected-before-run.json", {
        "control": "Fixed edge replaced by the same Command.goto destination",
        "source_sha256": source_hashes,
        "corrected_expected": {"removed_route_determination": "unknown", "drifted": False,
                               "comparison_status": "unknown", "exit_code": 3},
        "requested_expectation": args.expect,
        "baseline_expectation_is_known_failure": args.expect == "confirmed",
        "application_python_executed": False,
    })
    analyzer = analyzer_provenance(python, output)
    snapshots = {}
    for name in ("base", "head"):
        result, code = run_cli(python, output, name + "-snapshot", [
            "snapshot", "--root", output / name, "--config", output / "config.json",
            "--revision", name,
        ])
        if code != 0 or result is None:
            raise ValueError(f"{name} snapshot failed; raw output and command receipt preserved")
        snapshots[name] = result
    comparison, code = run_cli(python, output, "comparison", [
        "compare", output / "base-snapshot.json", output / "head-snapshot.json",
        "--fail-on-drift", "--format", "json",
    ])
    if comparison is None:
        raise ValueError("Comparison did not produce JSON; raw output preserved")
    removed = comparison["changes"]["edges"]["removed"]
    expected_drift = args.expect == "confirmed"
    route_match = len(removed) == 1 and all(removed[0].get(key) == value for key, value in {
        "source": "routing-review:main:node:a", "target": "routing-review:main:node:b",
        "relation": "routes_to", "determination": args.expect,
    }.items())
    checks = {
        "one_expected_route_difference": route_match,
        "drifted_matches_expectation": comparison["drifted"] is expected_drift,
        "comparison_status_matches_expectation": comparison["comparison_status"] == ("changed" if expected_drift else "unknown"),
        "exit_code_matches_expectation": code == (2 if expected_drift else 3),
        "fingerprints_differ": comparison["fingerprints_differ"] is True,
        "no_target_runtime_facts": all(not value["facts"] for value in snapshots.values()),
    }
    if not expected_drift:
        checks["enclosing_routing_remains_unknown"] = all(
            any(row["subject"] == "routing-review:main" and row["area"] == "routing" and
                row["status"] == "unknown" and row["reason"] == "GRAPH_NODE_RETURN_ROUTING_NOT_MODELED"
                for row in value["coverage"])
            and not any(row["subject"] == "routing-review:main" and row["area"] == "routing" and
                        row["status"] == "complete" for row in value["coverage"])
            for value in snapshots.values()
        )
    summary = {
        "analyzer": analyzer, "source_sha256": source_hashes, "expectation": args.expect,
        "known_failure_reproduced": expected_drift and all(checks.values()),
        "corrected_control_passed": not expected_drift and all(checks.values()),
        "checks": checks, "comparison_exit_code": code,
        "comparison_status": comparison["comparison_status"], "drifted": comparison["drifted"],
        "removed_edges": removed, "application_python_executed": False,
        "note": "This source comparison does not claim runtime behavioral equivalence or application safety.",
    }
    dump(output / "summary.json", summary)
    dump(output / "artifact-sha256.json", {
        path.relative_to(output).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(output.rglob("*")) if path.is_file() and path.name != "artifact-sha256.json"
    })
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
