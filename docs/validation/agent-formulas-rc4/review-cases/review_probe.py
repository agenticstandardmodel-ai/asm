"""Independent static-only review regressions; never import the case files."""

import argparse
import hashlib
import json
from pathlib import Path

import asm.agents
from asm.formula import Coupling


def formula_nodes(node):
    yield node
    for child in getattr(node, "children", ()):
        yield from formula_nodes(child)
    if getattr(node, "child", None) is not None:
        yield from formula_nodes(node.child)


def has_coupling(composite, operation, substrate):
    return Coupling(operation, substrate) in list(formula_nodes(composite.formula.root))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        raise SystemExit("refusing to overwrite previous results")
    args.output.mkdir(parents=True, exist_ok=True)
    root = Path(__file__).resolve().parent
    implementation = Path(asm.agents.__file__)
    before = hashlib.sha256(implementation.read_bytes()).hexdigest()
    cases = {}
    for name in [
        "global_constructor_rebound_later",
        "global_tool_receiver_rebound_later",
        "closure_tool_receiver_rebound_later",
        "compiled_child_response",
    ]:
        path = root / (name + ".py")
        report = asm.agents.analyze_agents(path, root=root)
        (args.output / (name + ".json")).write_text(
            json.dumps(report.to_dict(), indent=2) + "\n"
        )
        if name == "global_constructor_rebound_later":
            passed = not report.definitions
            expected = "No import-verified framework constructor after its global name is rebound."
        elif name.endswith("receiver_rebound_later"):
            passed = not any(
                has_coupling(composite, "W_t", "F_s")
                for definition in report.definitions for composite in definition.identity
            )
            expected = "No source-proven filesystem coupling from a receiver rebound to a non-Path object."
        else:
            parent_definitions = [d for d in report.definitions if d.identity.delegations]
            passed = bool(parent_definitions) and all(
                not has_coupling(d.identity[link.target], "C_t", "E_x")
                for d in parent_definitions for link in d.identity.delegations
            )
            expected = "An embedded runnable child returns through A_2 without a separate external response."
        cases[name] = {
            "source_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "expected": expected,
            "passed": passed,
            "definition_count": len(report.definitions),
            "formulas": [
                {"definition": d.id, "composite": c.name, "formula": c.notation()}
                for d in report.definitions for c in d.identity
            ],
        }
    after = hashlib.sha256(implementation.read_bytes()).hexdigest()
    if after != before:
        raise SystemExit("implementation changed during review run; discard this mixed run")
    output = {
        "scope": "independent_agent_definition_regressions",
        "target_python_executed": False,
        "agents_py_sha256": before,
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "cases": cases,
        "passed": all(row["passed"] for row in cases.values()),
    }
    (args.output / "summary.json").write_text(json.dumps(output, indent=2) + "\n")
    print(json.dumps({"passed": output["passed"], "cases": {k: v["passed"] for k, v in cases.items()}}, indent=2))


if __name__ == "__main__":
    main()
