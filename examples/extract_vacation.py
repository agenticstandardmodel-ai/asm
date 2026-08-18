"""
Demo: derive structural identity from the paper's own vacation-planning
Deep Agents example and print the formula, the declared/effective drift,
and a Mermaid graph for each composite.

Run with:  python examples/extract_vacation.py
"""

from pathlib import Path

from asm.extraction import extract, extract_declared
from asm import requirements as req
from asm.graph import StructuralGraph

FIXTURE = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "vacation_agent.py"


def main() -> None:
    effective = extract(str(FIXTURE))
    declared = extract_declared(str(FIXTURE))

    print("=== Effective structural identity (resolved deployment) ===")
    print(effective.summary())
    print()

    print("=== Declared structural identity (tool lists only) ===")
    print(declared.summary())
    print()

    print("=== Declared vs. effective drift ===")
    for report in req.diff(declared, effective):
        print(report)
        print()

    print("=== Mermaid graph (main-agent) ===")
    sg = StructuralGraph.from_identity(effective)
    print(sg.to_mermaid())


if __name__ == "__main__":
    main()
