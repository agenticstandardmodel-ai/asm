"""``asm`` command-line interface.

::

    asm agents agent.py                      # formulas for every recognized agent definition
    asm agents agent.py --select build_agent --format mermaid
    asm extract agent.py                     # print the effective formula(s)
    asm extract agent.py --declared          # print the declared-only formula(s)
    asm extract agent.py --format json
    asm extract agent.py --format mermaid > graph.mmd
    asm extract agent.py --format dot > graph.dot
    asm diff agent.py                        # declared vs. effective drift report
    asm diff agent.py --format json          # drift and coverage as JSON
    asm diff agent.py --fail-on-drift --fail-on-incomplete

Exit codes: 0 success, 1 extraction failure, 2 drift with --fail-on-drift
(also argparse usage errors), 3 incomplete analysis with
--fail-on-incomplete. When both flags apply, observed drift (2) takes
precedence; structured output carries both facts.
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


ROOT_HELP = (
    "project source root for resolving local imports (default: the source file's directory, "
    "or the directory above its outermost enclosing package)"
)

EXIT_DRIFT = 2
EXIT_INCOMPLETE = 3


def _print_coverage(diagnostics) -> bool:
    """Print unresolved and unmodeled references. A formula derived with
    any of these covers the analyzed portion of the construction only."""
    if not diagnostics:
        return False
    print(
        "\nINCOMPLETE ANALYSIS. These references were recognized but not resolved or not modeled, "
        "so results cover the analyzed portion only.",
        file=sys.stderr,
    )
    for d in diagnostics:
        print(f"  {d.composite}: {d.kind} {d.subject} {d.expression} at {d.location}\n      {d.reason}", file=sys.stderr)
    return True


def _cmd_extract(args: argparse.Namespace) -> int:
    fn = extract_declared if args.declared else extract
    try:
        identity = fn(args.source, root=args.root)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.format == "text":
        print(identity.summary())
        _print_review(identity)
        _print_coverage(identity.diagnostics)
    elif args.format == "json":
        print(json.dumps(identity.to_dict(), indent=2))
    elif args.format in ("mermaid", "dot"):
        sg = StructuralGraph.from_identity(identity)
        print(sg.to_mermaid() if args.format == "mermaid" else sg.to_dot())
        _print_coverage(identity.diagnostics)
    if args.fail_on_incomplete and not identity.complete:
        return EXIT_INCOMPLETE
    return 0


def _cmd_agents(args: argparse.Namespace) -> int:
    from asm.agents import analyze_agents

    try:
        bindings = None
        if args.bindings is not None:
            from pathlib import Path
            config_path = Path(args.bindings)
            if config_path.stat().st_size > 65536:
                raise ValueError("bindings file exceeds the 64 KiB bound")
            bindings = json.loads(config_path.read_text(encoding="utf-8"))
        result = analyze_agents(args.source, root=args.root, select=args.select, bindings=bindings)
        if args.format == "json":
            print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
        elif args.format in {"mermaid", "dot"}:
            if len(result.definitions) != 1:
                raise ValueError("drawing output needs one agent definition; use --select with an ID from text or JSON output")
            definition = result.definitions[0]
            graph = StructuralGraph.from_identity(definition.identity)
            print(graph.to_mermaid() if args.format == "mermaid" else graph.to_dot())
            _print_coverage(definition.identity.diagnostics)
        else:
            print(f"Agent definitions: {len(result.definitions)}")
            print("Scope: source definitions; runtime reachability is not assessed")
            for definition in result.definitions:
                data = definition.to_dict()
                print(f"\n{definition.id}")
                print(f"  {definition.constructor} at {definition.path}:{definition.line}")
                print(f"  Formula status: {data['formula_status']}")
                if definition.conditional:
                    print("  Conditional definition; alternatives are analyzed separately")
                for composite in definition.identity:
                    print(f"  {composite.name}: {composite.notation()}")
                for delegation in definition.identity.delegations:
                    print(f"  {delegation.notation()}")
                _print_review(definition.identity)
                _print_coverage(definition.identity.diagnostics)
            _print_coverage(result.diagnostics)
        if not result.definitions:
            return 1
        return EXIT_INCOMPLETE if args.fail_on_incomplete and not result.complete else 0
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _cmd_diff(args: argparse.Namespace) -> int:
    try:
        declared = extract_declared(args.source, root=args.root)
        effective = extract(args.source, root=args.root)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    reports = req.diff(declared, effective)
    gaps = req.coverage_gaps(declared, effective)
    any_drift = any(r.drifted for r in reports)
    complete = all(r.complete for r in reports) and not gaps
    if args.format == "json":
        payload = {
            "source": effective.source,
            "drifted": any_drift,
            "complete": complete,
            "reports": [r.to_dict() for r in reports],
            "diagnostics": [d.to_dict() for d in gaps],
        }
        print(json.dumps(payload, indent=2))
    else:
        for r in reports:
            print(r)
        _print_review(effective)
        diags = [d for r in reports for d in r.diagnostics] + gaps
        _print_coverage(diags)
    if any_drift and args.fail_on_drift:
        return EXIT_DRIFT
    if not complete and args.fail_on_incomplete:
        return EXIT_INCOMPLETE
    return 0


def _cmd_snapshot(args: argparse.Namespace) -> int:
    from asm.snapshot import snapshot, project_identity
    try:
        result = snapshot(args.root, args.config, revision=args.revision, evidence=args.evidence)
        if args.format == "json":
            print(json.dumps(result, indent=2, ensure_ascii=False))
        elif args.format in ("mermaid", "dot"):
            identity = project_identity(result)
            graph = StructuralGraph.from_identity(identity)
            print(graph.to_mermaid() if args.format == "mermaid" else graph.to_dot())
            _print_coverage(identity.diagnostics)
        else:
            scope = result["scope"]
            print(f"ASM application snapshot: {scope['app']} ({scope['profile']})")
            print(f"  revision: {scope['revision']}")
            print(f"  application graph fingerprint: {result['semantic_fingerprint']}")
            for owner, formula in result["formula"].items():
                print(f"  {owner}: {formula}")
            for gap in result["coverage"]:
                if gap["status"] == "unknown":
                    print(f"  UNKNOWN {gap.get('subject', scope['app'])}: {gap['area']} / {gap['reason']}")
        if args.fail_on_incomplete and any(c["status"] == "unknown" for c in result["coverage"]):
            return EXIT_INCOMPLETE
        return 0
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def _cmd_compare(args: argparse.Namespace) -> int:
    from asm.snapshot import compare_snapshots, load_policy, read_snapshot, render_comparison
    try:
        base, head = read_snapshot(args.base), read_snapshot(args.head)
        policy = load_policy(args.policy) if args.policy else None
        result = compare_snapshots(base, head, policy, fail_on_drift=args.fail_on_drift)
        print(json.dumps(result, indent=2, ensure_ascii=False) if args.format == "json" else render_comparison(result))
        return result["exit_code"]
    except (ValueError, OSError, TypeError, KeyError, RecursionError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="asm", description="Agentic Structural Model — extract structural identity from agent code.")
    sub = p.add_subparsers(dest="command", required=True)

    pa = sub.add_parser("agents", help="derive formulas for recognized agent definitions without resolving the full application")
    pa.add_argument("source", help="Python file containing agent definitions")
    pa.add_argument("--root", help=ROOT_HELP)
    pa.add_argument("--select", help="lexical function/class name or exact definition ID; omitted means all recognized definitions in the file")
    pa.add_argument("--bindings", help="JSON object of literal parameter values for one --select factory/method; does not execute configuration code")
    pa.add_argument("--format", choices=["text", "json", "mermaid", "dot"], default="text")
    pa.add_argument("--fail-on-incomplete", action="store_true", help="exit 3 when the selected agent formulas retain unresolved source structure")
    pa.set_defaults(func=_cmd_agents)

    pe = sub.add_parser("extract", help="derive structural identity from an agent source file")
    pe.add_argument("source", help="path to a Python source file")
    pe.add_argument("--declared", action="store_true", help="derive from declared tool lists only (omit harness-supplied capabilities)")
    pe.add_argument("--format", choices=["text", "json", "mermaid", "dot"], default="text")
    pe.add_argument("--root", help=ROOT_HELP)
    pe.add_argument("--fail-on-incomplete", action="store_true", help="exit 3 if any reference was unresolved or unmodeled")
    pe.set_defaults(func=_cmd_extract)

    pd = sub.add_parser("diff", help="compare declared vs. effective structural identity (drift check)")
    pd.add_argument("source", help="path to a Python source file")
    pd.add_argument("--fail-on-drift", action="store_true", help="exit 2 if any composite drifted")
    pd.add_argument(
        "--fail-on-incomplete",
        action="store_true",
        help="exit 3 if the analysis is incomplete (drift exit 2 takes precedence when both apply)",
    )
    pd.add_argument("--format", choices=["text", "json"], default="text")
    pd.add_argument("--root", help=ROOT_HELP)
    pd.set_defaults(func=_cmd_diff)

    ps = sub.add_parser("snapshot", help="snapshot one explicitly configured LangChain-family application")
    ps.add_argument("--root", required=True, help="project source root (read only; target Python is never imported)")
    ps.add_argument("--config", required=True, help="application configuration in TOML or JSON")
    ps.add_argument("--revision", help="revision label; a verified Python-source digest is always recorded")
    ps.add_argument("--evidence", action="append", default=[], help="optional scoped inventory/test evidence JSON (repeatable)")
    ps.add_argument("--format", choices=["json", "text", "mermaid", "dot"], default="json",
                    help="JSON/text application report, or Mermaid/DOT drawing of the partial ASM identity")
    ps.add_argument("--fail-on-incomplete", action="store_true", help="exit 3 if any coverage area is unknown")
    ps.set_defaults(func=_cmd_snapshot)

    pc = sub.add_parser("compare", help="compare versioned application snapshots and evaluate policy on the head")
    pc.add_argument("base", help="baseline snapshot JSON")
    pc.add_argument("head", help="candidate snapshot JSON")
    pc.add_argument("--policy", help="trusted policy TOML or JSON, evaluated independently on the head")
    pc.add_argument("--format", choices=["text", "json"], default="text")
    pc.add_argument("--fail-on-drift", action="store_true", help="exit 2 for known structural drift, 3 for unresolved comparison")
    pc.set_defaults(func=_cmd_compare)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
