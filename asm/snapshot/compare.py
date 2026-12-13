"""Typed revision differences and three-valued, evidence-specific policy checks."""

from __future__ import annotations

from pathlib import Path

from .config import read_data
from .model import (FACT_KINDS, PREDICATES, SCHEMA_VERSION, canonical_json,
                    semantic_graph, validate_snapshot)

POLICY_FIELDS = {"id", "subject", "predicate", "object", "kind", "expected", "scenario_id"}


def validate_policy(policy: dict) -> dict:
    if not isinstance(policy, dict) or set(policy) - {"schema_version", "checks"}:
        raise ValueError("policy must contain schema_version and checks only")
    if policy.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported policy schema_version")
    checks = policy.get("checks")
    if not isinstance(checks, list) or not checks:
        raise ValueError("an explicit policy must contain at least one check")
    ids = set()
    for check in checks:
        if not isinstance(check, dict) or set(check) - POLICY_FIELDS:
            raise ValueError("invalid policy check fields")
        for field in ("id", "subject", "predicate", "object", "kind"):
            if not isinstance(check.get(field), str) or not check[field]:
                raise ValueError(f"policy check requires a nonempty {field}")
        if check["id"] in ids:
            raise ValueError("policy check IDs must be unique")
        ids.add(check["id"])
        if check["predicate"] not in PREDICATES or check["kind"] not in FACT_KINDS:
            raise ValueError("invalid policy predicate or evidence kind")
        if check.get("expected", "present") not in {"present", "absent"}:
            raise ValueError("policy expected must be present or absent")
        if check["kind"] == "observed" and not isinstance(check.get("scenario_id"), str):
            raise ValueError("observed policy checks require a named scenario_id")
        if "scenario_id" in check and (not check["scenario_id"] or check["kind"] != "observed"):
            raise ValueError("scenario_id is a nonempty controlled-test scenario identifier")
        admitted = {
            "declared": {"registers_tool", "requires_approval", "may_write"},
            "inventory": {"loaded_tool", "configured_host"},
            "observed": {"host_presents_request", "host_returns_decision", "no_write_before_approval", "approved_write", "rejected_no_write"},
        }
        if check["predicate"] not in admitted[check["kind"]]:
            raise ValueError("requested evidence kind cannot establish this policy predicate")
    return policy


def load_policy(path: str | Path) -> dict:
    return validate_policy(read_data(path))


def evaluate_policy(snapshot: dict, policy: dict | None) -> list[dict]:
    validate_snapshot(snapshot)
    if policy is None:
        return []
    validate_policy(policy)
    evidence = {e["id"]: e for e in snapshot["evidence"]}
    node_ids = {n["id"] for n in snapshot["nodes"]}
    results = []
    for check in policy["checks"]:
        matches = [f for f in snapshot["facts"]
                   if all(f.get(k) == check[k] for k in ("subject", "predicate", "object", "kind"))]
        if "scenario_id" in check:
            matches = [f for f in matches if any(evidence[e].get("scenario_id") == check["scenario_id"]
                                               for e in f.get("evidence_ids", []))]
        refs = sorted({e for f in matches for e in f.get("evidence_ids", [])})
        statuses = {f["status"] for f in matches}
        expected = check.get("expected", "present")
        opposite = "absent" if expected == "present" else "present"
        if check["subject"] not in node_ids or check["object"] not in node_ids:
            status, reason = "unknown", "REQUIRED_COMPONENT_UNRESOLVED"
        elif {"present", "absent"} <= statuses:
            status, reason = "unknown", "CONFLICTING_EVIDENCE"
        elif opposite in statuses:
            status, reason = "fail", "SUPPORTED_CONTRADICTION"
        elif "unknown" in statuses:
            status, reason = "unknown", "UNRESOLVED_EVIDENCE"
        elif expected in statuses:
            status, reason = "pass", "REQUIRED_FACT_ESTABLISHED"
        else:
            status, reason = "unknown", "NO_MATCHING_EVIDENCE"
        results.append({**check, "expected": expected, "status": status, "reason": reason,
                        "evidence_ids": refs})
    return results


def _set_diff(base: list[dict], head: list[dict]) -> dict:
    before = {canonical_json(row): row for row in base}
    after = {canonical_json(row): row for row in head}
    return {"added": [after[k] for k in sorted(after.keys() - before.keys())],
            "removed": [before[k] for k in sorted(before.keys() - after.keys())]}


def _fact_view(snapshot: dict) -> list[dict]:
    evidence = {e["id"]: e for e in snapshot["evidence"]}
    rows = []
    for fact in snapshot["facts"]:
        row = {k: fact[k] for k in ("subject", "predicate", "object", "kind", "status")}
        if fact["kind"] == "observed":
            row["scenarios"] = sorted({evidence[e]["scenario_id"] for e in fact.get("evidence_ids", [])})
        rows.append(row)
    return rows


def _change_gaps(row: dict, category: str, snapshots: tuple[dict, dict]) -> list[dict]:
    """A missing row is absence only when the relevant source scope is closed.

    Do not hide a known approval change merely because a neighboring host or
    effect is unresolved. Do not turn parser coverage loss into confirmed drift.
    """
    if category == "edges":
        predicate = row["relation"]
        if predicate in {"may_write", "requires_approval"}:
            obj = row["source"] if predicate == "requires_approval" else row["target"]
            statuses = [{f["status"] for f in snapshot["facts"] if f["kind"] == "declared" and
                         f["subject"] == row["source"] and f["predicate"] == predicate and f["object"] == obj}
                        for snapshot in snapshots]
            if statuses in ([{"present"}, {"absent"}], [{"absent"}, {"present"}]):
                # Exact target/gate evidence remains valid even when a
                # heuristic formula classification or neighboring effect is
                # unresolved. This is a per-fact determination.
                return []
        area = {"registers_tool": "tools", "requires_approval": "approval", "may_write": "effects",
                "routes_to": "routing", "delegates_to": "routing", "uses_backend": "framework",
                "contains": "framework"}[row["relation"]]
        subjects = (row["source"], row["target"])
    else:
        area = {"tool": "tools", "approval_rule": "approval", "graph": "routing",
                "agent": "framework", "state_target": "effects", "backend": "framework",
                "application": "framework", "host": "host"}[row["kind"]]
        subjects = (row["id"],)
        if row.get("attributes", {}).get("resolution") == "unknown":
            return [{"reason": "UNRESOLVED_COMPONENT"}]
    gaps = []
    for snapshot in snapshots:
        for gap in snapshot["coverage"]:
            if gap["status"] != "unknown" or gap["area"] not in {area, "framework"}:
                continue
            subject = gap.get("subject", snapshot["scope"]["app"])
            if any(s == subject or s.startswith(subject + ":") for s in subjects):
                gaps.append(gap)
    return gaps


def compare_snapshots(base: dict, head: dict, policy: dict | None = None, *, fail_on_drift: bool = False) -> dict:
    """Compare with one analyzer, evaluate the head independently of its baseline.

    Exit 0 is advisory success unless the requested checks all pass. It is never
    a statement of whole-application safety or complete behavior equivalence.
    """
    validate_snapshot(base)
    validate_snapshot(head)
    for key in ("app", "profile", "adapter_version"):
        if base["scope"][key] != head["scope"][key]:
            raise ValueError(f"incompatible snapshot {key}; analyze the same configured scope")
    if sorted(base["scope"]["entrypoints"]) != sorted(head["scope"]["entrypoints"]):
        raise ValueError("incompatible entrypoint scope; use the same stable component IDs")
    old_graph, new_graph = semantic_graph(base), semantic_graph(head)
    graph_diff = {key: _set_diff(old_graph[key], new_graph[key]) for key in ("nodes", "edges")}
    for category, delta in graph_diff.items():
        for direction, rows in delta.items():
            for row in rows:
                # Presence in one revision does not establish absence in the
                # other. Keep unresolved differences visible and non-passing.
                gaps = _change_gaps(row, category, (base, head))
                row["determination"] = "unknown" if gaps else "confirmed"
                if gaps:
                    row["reasons"] = sorted({g["reason"] for g in gaps})
    drifted = any(row["determination"] == "confirmed" for delta in graph_diff.values()
                  for rows in delta.values() for row in rows)
    unresolved_changes = any(row["determination"] == "unknown" for delta in graph_diff.values()
                             for rows in delta.values() for row in rows)
    checks = evaluate_policy(head, policy)
    # Optional inventory/host evidence is not required to compare *source*
    # graphs. Unsupported structural paths do prevent a blocking no-drift pass.
    comparison_gaps = []
    nonstructural = {"host", "inventory", "observations", "outcome", "evidence", "dependencies"}
    for side, snapshot in (("base", base), ("head", head)):
        for row in snapshot["coverage"]:
            if row["status"] == "unknown" and row["area"] not in nonstructural:
                comparison_gaps.append({"snapshot": side, **row})
    comparison_status = "changed" if drifted else ("unknown" if comparison_gaps or unresolved_changes else "unchanged")
    failed = any(c["status"] == "fail" for c in checks)
    unknown = any(c["status"] == "unknown" for c in checks)
    if failed or (fail_on_drift and drifted):
        exit_code = 2
    elif unknown or (fail_on_drift and (comparison_gaps or unresolved_changes)):
        exit_code = 3
    else:
        exit_code = 0
    policy_status = "not_requested" if policy is None else ("fail" if failed else "unknown" if unknown else "pass")
    return {
        "schema_version": SCHEMA_VERSION,
        "base_scope": base["scope"], "head_scope": head["scope"],
        "drifted": drifted, "fingerprints_differ": base["semantic_fingerprint"] != head["semantic_fingerprint"],
        "comparison_status": comparison_status,
        "comparison_gaps": comparison_gaps, "changes": graph_diff,
        "fact_changes": _set_diff(_fact_view(base), _fact_view(head)),
        "formula": {"base": base["formula"], "head": head["formula"]},
        "policy_status": policy_status, "checks": checks,
        "evidence": {"base": base["evidence"], "head": head["evidence"]},
        "coverage": {"base": base["coverage"], "head": head["coverage"]},
        "exit_code": exit_code,
    }


def render_comparison(report: dict) -> str:
    scope = report["head_scope"]
    lines = [f"ASM application comparison: {scope['app']} ({scope['profile']})",
             f"  Source structure: {report['comparison_status'].upper()}",
             f"  Head policy: {report['policy_status'].upper()}"]
    for kind, changes in report["changes"].items():
        for change in ("added", "removed"):
            for row in changes[change]:
                label = row["id"] if kind == "nodes" else f"{row['source']} --{row['relation']}--> {row['target']}"
                lines.append(f"  {change} ({row['determination']}): {label}")
    for direction, rows in report["fact_changes"].items():
        for row in rows:
            if row["kind"] != "declared":
                scenario = f" scenarios={','.join(row.get('scenarios', []))}" if row["kind"] == "observed" else ""
                lines.append(f"  Evidence fact {direction}: {row['subject']} {row['predicate']} {row['object']} = {row['status']} [{row['kind']}]{scenario}")
    evidence = {e["id"]: e for e in report["evidence"]["head"]}
    for check in report["checks"]:
        lines.append(f"  {check['id']}: {check['status'].upper()} ({check['reason']})")
        lines.append(f"    {check['subject']} {check['predicate']} {check['object']} [{check['kind']}]")
        for ref in check["evidence_ids"]:
            item = evidence[ref]
            suffix = f" scenario={item['scenario_id']}" if "scenario_id" in item else ""
            lines.append(f"    evidence: {item['locator']}{suffix}")
    head_gaps = [c for c in report["coverage"]["head"] if c["status"] == "unknown"]
    if head_gaps:
        lines.append("  Coverage gaps:")
        for gap in head_gaps:
            lines.append(f"    {gap.get('subject', scope['app'])}: {gap['area']} / {gap['reason']}")
    if report["policy_status"] == "not_requested":
        lines.append("  Advisory only: no policy was requested.")
    lines.append("  Structural matches do not establish equivalent runtime behavior.")
    return "\n".join(lines)
