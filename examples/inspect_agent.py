"""Run: python examples/inspect_agent.py [path/to/agent.py]

Defaults to the adjacent minimal_agent.py. Only ASM is required.
"""

from pathlib import Path
import sys

from asm.extraction import extract, extract_declared
from asm.graph import StructuralGraph
from asm.requirements import NoCoupling, diff, evaluate_all


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("minimal_agent.py")
    effective = extract(str(source))
    declared = extract_declared(str(source))
    print(effective.summary())
    for report in diff(declared, effective):
        print(report)
    for composite in effective:
        for diagnostic in composite.metadata.get("review", []):
            print("NEEDS REVIEW:", composite.name, diagnostic)
    for result in evaluate_all(effective, [NoCoupling("W_t")]):
        print(result)
    print(StructuralGraph.from_identity(effective).to_mermaid())


if __name__ == "__main__":
    main()
