"""``asm`` command-line interface.

::

    asm extract agent.py                     # print the effective formula(s)
    asm extract agent.py --declared          # print the declared-only formula(s)
    asm extract agent.py --format json
    asm extract agent.py --format mermaid > graph.mmd
    asm extract agent.py --format dot > graph.dot
    asm diff agent.py                        # declared vs. effective drift report
"""

from __future__ import annotations

import argparse
import json
import sys

from asm.extraction import extract, extract_declared
from asm.graph import StructuralGraph
from asm import requirements as req


def _print_review(identity) -> bool:
    """Print any capability whose operation element was not confidently
    derived. These rows are still *in* the formula — the classifier fails
    safe toward the more capable operation — but a structural identity is
    only as trustworthy as its weakest classification, so the CLI never
    reports one without also reporting what it had to guess at."""
    rows = [
        (c.name, r)
        for c in identity.composites.values()
        for r in c.metadata.get("review", [])
    ]
    if not rows:
        return False
    print("\nNEEDS REVIEW — operation elements inferred under ambiguity:", file=sys.stderr)
    for composite_name, r in rows:
        print(
            f"  {composite_name}: {r['tool']} -> {r['element']} "
            f"(confidence: {r['confidence']})\n      {r['reason']}",
            file=sys.stderr,
        )
    return True


def _cmd_extract(args: argparse.Namespace) -> int:
    fn = extract_declared if args.declared else extract
    try:
        identity = fn(args.source)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.format == "text":
        print(identity.summary())
        _print_review(identity)
    elif args.format == "json":
        print(json.dumps(identity.to_dict(), indent=2))
    elif args.format in ("mermaid", "dot"):
        sg = StructuralGraph.from_identity(identity)
        print(sg.to_mermaid() if args.format == "mermaid" else sg.to_dot())
    return 0


def _cmd_diff(args: argparse.Namespace) -> int:
    try:
        declared = extract_declared(args.source)
        effective = extract(args.source)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    reports = req.diff(declared, effective)
    any_drift = False
    for r in reports:
        print(r)
        any_drift = any_drift or r.drifted
    _print_review(effective)
    return 2 if any_drift and args.fail_on_drift else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="asm", description="Agentic Structural Model — extract structural identity from agent code.")
    sub = p.add_subparsers(dest="command", required=True)

    pe = sub.add_parser("extract", help="derive structural identity from an agent source file")
    pe.add_argument("source", help="path to a Python source file")
    pe.add_argument("--declared", action="store_true", help="derive from declared tool lists only (omit harness-supplied capabilities)")
    pe.add_argument("--format", choices=["text", "json", "mermaid", "dot"], default="text")
    pe.set_defaults(func=_cmd_extract)

    pd = sub.add_parser("diff", help="compare declared vs. effective structural identity (drift check)")
    pd.add_argument("source", help="path to a Python source file")
    pd.add_argument("--fail-on-drift", action="store_true", help="exit 2 if any composite drifted")
    pd.set_defaults(func=_cmd_diff)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
