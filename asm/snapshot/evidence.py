"""Import narrowly typed, build-scoped evidence as data, never as executable code.

These are caller-supplied attestations, not cryptographically verified claims.
Only a trusted fixture/CI producer should supply them to a blocking policy.
Source inspection and inventories cannot make controlled-test observations.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path


INVENTORY_PREDICATES = frozenset({"loaded_tool", "configured_host"})
TEST_PREDICATES = frozenset({
    "host_presents_request", "host_returns_decision", "no_write_before_approval",
    "approved_write", "rejected_no_write",
})
REQUIRED_SCOPE = frozenset({
    "app", "revision", "profile", "source_digest", "config_digest",
    "dependency_digest", "adapter_version",
})
MAX_BYTES = 1024 * 1024
MAX_FACTS = 10000
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,199}\Z")


def _object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError("duplicate key in evidence JSON")
        out[key] = value
    return out


def _keys(value, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= value.keys():
        raise ValueError("evidence is missing required fields")
    if value.keys() - set(required) - set(optional):
        raise ValueError("evidence contains unsupported fields; export sanitized facts only")


def _identifier(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError("evidence identifiers must be short public logical identifiers")


def _validate(payload, nodes, snapshot_scope):
    _keys(payload, {"schema_version", "type", "scope", "evidence_id", "facts"}, {"scenario_id"})
    if payload["schema_version"] != "1":
        raise ValueError("unsupported evidence schema_version")
    if not isinstance(payload["type"], str) or payload["type"] not in {"inventory", "controlled_test"}:
        raise ValueError("unsupported evidence type")
    _identifier(payload["evidence_id"])
    _keys(payload["scope"], REQUIRED_SCOPE)
    for key, value in payload["scope"].items():
        if key == "dependency_digest" and value is None:
            continue
        if not isinstance(value, str) or not value or len(value) > 256:
            raise ValueError("evidence scope values must be bounded nonempty strings")
        if key.endswith("_digest") and (len(value) != 64 or any(char not in "0123456789abcdef" for char in value)):
            raise ValueError("evidence scope digests must be SHA256 values")
    if payload["type"] == "controlled_test":
        if "scenario_id" not in payload:
            raise ValueError("controlled evidence requires scenario_id")
        _identifier(payload["scenario_id"])
    elif "scenario_id" in payload:
        raise ValueError("inventory cannot claim a controlled scenario")
    if not isinstance(payload["facts"], list) or len(payload["facts"]) > MAX_FACTS:
        raise ValueError("evidence facts must be a bounded list")
    predicates = TEST_PREDICATES if payload["type"] == "controlled_test" else INVENTORY_PREDICATES
    same_scope = all(snapshot_scope.get(key) == value for key, value in payload["scope"].items())
    seen = set()
    for fact in payload["facts"]:
        _keys(fact, {"subject", "predicate", "object", "status"})
        if not isinstance(fact["predicate"], str) or fact["predicate"] not in predicates:
            raise ValueError("evidence type cannot support the supplied predicate")
        if not isinstance(fact["status"], str) or fact["status"] not in {"present", "absent", "unknown"}:
            raise ValueError("invalid evidence fact status")
        for key in ("subject", "object"):
            if not isinstance(fact[key], str) or not fact[key] or len(fact[key]) > 4096:
                raise ValueError("evidence fact references must be bounded logical identifiers")
            if same_scope and fact[key] not in nodes:
                raise ValueError("evidence fact references an unknown snapshot node")
        triple = tuple(fact[k] for k in ("subject", "predicate", "object"))
        if triple in seen:
            raise ValueError("duplicate fact in evidence input")
        seen.add(triple)
        if not same_scope:
            # A stale application's old node can legitimately be absent from
            # the selected build. Its claims will all be discarded below.
            continue
        subject_kind = nodes[fact["subject"]]["kind"]
        object_kind = nodes[fact["object"]]["kind"]
        predicate = fact["predicate"]
        if predicate == "loaded_tool":
            valid = subject_kind in {"agent", "graph"} and object_kind == "tool"
        elif predicate == "configured_host":
            valid = subject_kind in {"application", "agent", "graph"} and object_kind == "host"
        elif predicate.startswith("host_"):
            valid = subject_kind == "host" and object_kind == "tool"
        else:
            valid = subject_kind == "tool" and object_kind == "state_target"
        if not valid:
            raise ValueError("evidence predicate has incompatible subject/object node types")


def _area(predicate):
    if predicate.startswith("host_") or predicate == "configured_host":
        return "host"
    if predicate == "loaded_tool":
        return "inventory"
    return "outcome"


def _coverage(snapshot, subject, predicate, reason, evidence_ids):
    row = {
        "subject": subject, "area": _area(predicate), "status": "unknown",
        "reason": reason, "evidence_ids": sorted(evidence_ids),
    }
    if row not in snapshot["coverage"]:
        snapshot["coverage"].append(row)


def import_evidence(snapshot: dict, paths: list[Path]) -> dict:
    """Return a copy with matching attestations merged and stale claims unknown.

    Malformed, duplicate or over-claiming files raise ``ValueError`` atomically.
    A well-formed file for another build/profile is retained as provenance but
    none of its claims becomes a present or absent fact for this snapshot.
    Conflicting observations produce unknown, never last-writer-wins success.
    """
    result = copy.deepcopy(snapshot)
    for key in ("facts", "evidence", "coverage"):
        result.setdefault(key, [])
    nodes = {node["id"]: node for node in result["nodes"]}
    existing_ids = {record["id"] for record in result["evidence"]}
    scenarios = {record["id"]: record.get("scenario_id") for record in result["evidence"]}
    for path in paths:
        path = Path(path)
        try:
            with path.open("rb") as stream:
                raw = stream.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES:
                raise ValueError("evidence input exceeds one MiB")
            payload = json.loads(raw, object_pairs_hook=_object)
        except (OSError, UnicodeError, json.JSONDecodeError, RecursionError) as exc:
            raise ValueError("cannot read evidence JSON") from exc
        _validate(payload, nodes, result["scope"])
        evidence_id = payload["evidence_id"]
        if evidence_id in existing_ids:
            raise ValueError("duplicate evidence_id")
        existing_ids.add(evidence_id)
        record = {
            "id": evidence_id, "type": payload["type"], "locator": path.name,
            "sha256": hashlib.sha256(raw).hexdigest(), "scope": payload["scope"],
        }
        if "scenario_id" in payload:
            record["scenario_id"] = payload["scenario_id"]
        result["evidence"].append(record)
        scenarios[evidence_id] = record.get("scenario_id")
        matches = all(result["scope"].get(key) == value for key, value in payload["scope"].items())
        kind = "observed" if payload["type"] == "controlled_test" else "inventory"
        for fact in payload["facts"]:
            triple = tuple(fact[key] for key in ("subject", "predicate", "object"))
            if not matches:
                subject = fact["subject"] if fact["subject"] in nodes else result["scope"]["app"]
                _coverage(result, subject, fact["predicate"], "EVIDENCE_SCOPE_MISMATCH", [evidence_id])
                continue
            incoming = {**fact, "kind": kind, "evidence_ids": [evidence_id]}
            same = next((row for row in result["facts"] if row.get("kind") == kind and
                         tuple(row[key] for key in ("subject", "predicate", "object")) == triple and
                         {scenarios.get(ref) for ref in row["evidence_ids"]} == {payload.get("scenario_id")}), None)
            if same is None:
                result["facts"].append(incoming)
            else:
                same["evidence_ids"] = sorted(set(same["evidence_ids"]) | {evidence_id})
                if same["status"] != incoming["status"]:
                    same["status"] = "unknown"
                    same["reason"] = "EVIDENCE_CONFLICT"
                    _coverage(result, fact["subject"], fact["predicate"], "EVIDENCE_CONFLICT", same["evidence_ids"])
            if incoming["status"] == "unknown":
                _coverage(result, fact["subject"], fact["predicate"], "EVIDENCE_UNRESOLVED", [evidence_id])
    host_refs = sorted({ref for fact in result["facts"]
                        if fact.get("kind") == "observed" and fact.get("predicate", "").startswith("host_")
                        for ref in fact.get("evidence_ids", [])})
    if host_refs:
        for gap in result["coverage"]:
            if gap.get("area") == "host" and gap.get("reason") == "NO_HOST_EVIDENCE":
                # A named scenario is evidence about that run, not universal
                # host interoperability. Keep the global boundary unknown.
                gap["reason"] = "HOST_EVIDENCE_SCENARIO_SCOPED"
                gap["evidence_ids"] = host_refs
    return result
