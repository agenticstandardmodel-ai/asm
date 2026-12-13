"""Versioned application graph and its projection into ASM structural identity.

The application fingerprint compares configuration relationships beyond ASM's
elemental notation. It is not a second definition of the paper's identity.
The theoretical graph is built from projected formulas and boundary relations.
Neither representation imports or executes the target framework.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, TYPE_CHECKING

from asm.boundary import InputBoundary
from asm.coverage import Diagnostic, UNMODELED, UNRESOLVED
from asm.formula import Bond, Coupling, Formula, Gated, Leaf
from asm.identity import Composite, StructuralIdentity

if TYPE_CHECKING:
    from asm.graph import StructuralGraph

SCHEMA_VERSION = "1"
ADAPTER_VERSION = "langchain-family/0.3.0rc2"
NODE_KINDS = {"application", "agent", "graph", "tool", "approval_rule", "host", "state_target", "backend"}
RELATIONS = {"contains", "registers_tool", "delegates_to", "routes_to", "requires_approval", "may_write", "uses_backend"}
FACT_KINDS = {"declared", "inventory", "observed"}
FACT_STATUSES = {"present", "absent", "unknown"}
PREDICATES = {
    "registers_tool", "requires_approval", "may_write", "loaded_tool", "configured_host",
    "host_presents_request", "host_returns_decision", "no_write_before_approval",
    "approved_write", "rejected_no_write",
}


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False)


def digest(value: Any) -> str:
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def semantic_graph(snapshot: dict) -> dict:
    """Exclude locators, display labels, observations and all other provenance.

    Lists *inside* an attribute remain ordered, for control paths and decisions.
    Node/edge collections are unordered sets of typed facts.
    """
    nodes = [{"id": n["id"], "kind": n["kind"], "attributes": n.get("attributes", {})}
             for n in snapshot["nodes"]]
    edges = [{"source": e["source"], "target": e["target"], "relation": e["relation"],
              "attributes": e.get("attributes", {})} for e in snapshot["edges"]]
    return {"nodes": sorted(nodes, key=canonical_json), "edges": sorted(edges, key=canonical_json)}


def fingerprint(snapshot: dict) -> str:
    """Fingerprint the application graph, not an implementation-invariant ASM identity."""
    return digest(semantic_graph(snapshot))


def _project_formulas(snapshot: dict) -> dict[str, Formula]:
    """Build the shared formula objects used by both projection APIs.

    Opaque native graph nodes only imply execution/workflow state. Cognition is
    projected for recognized agent constructors, never arbitrary Python nodes.
    A gate is a source configuration claim here, not runtime enforcement.
    """
    nodes = {n["id"]: n for n in snapshot["nodes"]}
    gated = {e["source"] for e in snapshot["edges"] if e["relation"] == "requires_approval"}
    result = {}
    for owner in sorted(nodes):
        node = nodes[owner]
        if node["kind"] not in {"agent", "graph"}:
            continue
        attrs = node.get("attributes", {})
        if attrs.get("role") == "boundary" or attrs.get("resolution") == "unknown":
            # An unsupported selected symbol is a coverage placeholder, not
            # evidence that an agent execution-state element was recovered.
            continue
        recognized_agent = node["kind"] == "agent" and (bool(attrs.get("constructor")) or
                           (attrs.get("framework") == "deepagents" and attrs.get("role") == "subagent"))
        children = [Leaf("G_c"), Leaf("W_m")] if recognized_agent else [Leaf("W_s")] if node["kind"] == "graph" else []
        if attrs.get("constructor") == "create_deep_agent":
            children.append(Leaf("W_s"))
        tool_ids = sorted({e["target"] for e in snapshot["edges"]
                           if e["source"] == owner and e["relation"] == "registers_tool"})
        for tool_id in tool_ids:
            attrs = nodes[tool_id].get("attributes", {})
            operation = attrs.get("operation")
            substrate = attrs.get("substrate")
            if operation and substrate:
                coupling = Coupling(operation, substrate)
                children.append(Gated(coupling) if tool_id in gated else coupling)
        if recognized_agent:
            children.append(Coupling("C_t", "E_x"))
        result[owner] = Formula(Bond(Leaf("E_s"), tuple(children)))
    return result


def project_formula(snapshot: dict) -> dict[str, str]:
    """Return the backward-compatible dictionary of composite formula strings.

    A formula describes internal composition. Use :func:`project_identity` for
    the associated input and delegation boundaries as well as source coverage.
    """
    return {owner: formula.notation() for owner, formula in _project_formulas(snapshot).items()}


def project_identity(snapshot: dict) -> StructuralIdentity:
    """Project supported source structure into ASM's existing identity model.

    This is a partial *effective* identity mechanically derived from source,
    not an author's declared architecture or a verified deployment closure.
    The snapshot fact kind ``declared`` is a separate evidence vocabulary.
    Configured entries supply generic input interfaces only: they do not prove
    that an external host is running or that invocation has occurred.

    Application membership is not containment. Backend names do not establish
    sandbox boundaries, and routing edges do not establish action selection.
    Observations, inventory attestations and their coverage never contribute
    elements, boundaries, or diagnostics to this source projection.
    """
    identity = StructuralIdentity(
        kind="effective", source="ASM source projection (partial; selected entries)"
    )
    scope = snapshot.get("scope", {})
    app = scope.get("app")
    entries = {f"{app}:{entry}" for entry in scope.get("entrypoints", [])} if app else set()
    for owner, formula in _project_formulas(snapshot).items():
        is_entry = owner in entries
        identity.add(Composite(
            owner, formula,
            input_boundaries=[InputBoundary()] if is_entry else [],
            metadata={"input_boundary_basis": "configured_entrypoint"} if is_entry else {},
        ))

    def note(subject: str, area: str, reason: str) -> None:
        # Logical component IDs provide stable ownership without copying source
        # locations, evidence IDs, framework names, or observed outcomes.
        owner = max((name for name in identity.composites
                     if subject == name or subject.startswith(name + ":")),
                    key=len, default=app or "application")
        kind = UNRESOLVED if reason.startswith(("UNRESOLVED", "ENTRYPOINT")) else UNMODELED
        identity.note(Diagnostic(kind, owner, area, subject, reason))

    if not entries:
        note(app or "application", "input-boundary", "ENTRYPOINT_SCOPE_NOT_AVAILABLE")
    for entry in sorted(entries - identity.composites.keys()):
        note(entry, "input-boundary", "ENTRYPOINT_NOT_PROJECTED")

    delegations = {(edge["source"], edge["target"]) for edge in snapshot["edges"]
                   if edge["relation"] == "delegates_to"}
    for source, target in sorted(delegations):
        if source in identity.composites and target in identity.composites:
            identity.delegate(source, target)
        else:
            note(source, "delegation", "DELEGATION_ENDPOINT_NOT_PROJECTED")

    # Routing is retained by the application graph. Until an ASM mapping is
    # supported, do not quietly present its omission as a complete identity.
    for source in sorted({edge["source"] for edge in snapshot["edges"]
                          if edge["relation"] == "routes_to"}):
        note(source, "routing", "APPLICATION_ROUTING_NOT_PROJECTED")

    for gap in snapshot.get("coverage", []):
        if (gap.get("status") != "unknown" or
                gap.get("area") in {"host", "inventory", "outcome"} or
                gap.get("reason", "").startswith("EVIDENCE_")):
            continue
        note(gap.get("subject", app or "application"), gap["area"], gap["reason"])
    identity.diagnostics.sort(key=lambda diagnostic: canonical_json(diagnostic.to_dict()))
    return identity


def project_graph(snapshot: dict) -> StructuralGraph:
    """Render the same projected identity through ASM's existing graph model.

    Call ``to_mermaid()`` or ``to_dot()`` on the result. Application-only nodes
    and relationships remain in the snapshot, rather than becoming elements.
    """
    from asm.graph import StructuralGraph

    return StructuralGraph.from_identity(project_identity(snapshot))


def _text(value: Any, where: str) -> None:
    if not isinstance(value, str) or not value or len(value) > 4096:
        raise ValueError(f"{where} must be a nonempty string (at most 4096 characters)")


def _rows(snapshot: dict, name: str) -> list:
    value = snapshot.get(name)
    if not isinstance(value, list) or any(not isinstance(r, dict) for r in value):
        raise ValueError(f"snapshot {name} must be a list of objects")
    return value


def validate_snapshot(snapshot: dict, *, verify_identity: bool = True) -> dict:
    """Reject malformed references and incompatible data before policy evaluation."""
    if not isinstance(snapshot, dict) or snapshot.get("schema_version") != SCHEMA_VERSION:
        raise ValueError("unsupported snapshot schema_version; regenerate both snapshots with this analyzer")
    scope = snapshot.get("scope")
    if not isinstance(scope, dict):
        raise ValueError("snapshot scope must be an object")
    for name in ("app", "revision", "profile", "adapter_version", "source_digest", "config_digest"):
        _text(scope.get(name), f"scope.{name}")
    if scope["adapter_version"] != ADAPTER_VERSION:
        raise ValueError("unsupported adapter_version; regenerate both snapshots with this analyzer")
    if not isinstance(scope.get("entrypoints"), list) or not scope["entrypoints"]:
        raise ValueError("scope.entrypoints must contain stable component IDs")
    if len(set(scope["entrypoints"])) != len(scope["entrypoints"]):
        raise ValueError("scope.entrypoints must be unique")
    for component in scope["entrypoints"]:
        _text(component, "scope.entrypoints entry")
    for name in ("source_digest", "config_digest"):
        value = scope[name]
        if len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
            raise ValueError(f"scope.{name} must be a SHA256 digest")
    dependency_digest = scope.get("dependency_digest")
    if "dependency_digest" not in scope or (dependency_digest is not None and
            (not isinstance(dependency_digest, str) or len(dependency_digest) != 64 or
             any(c not in "0123456789abcdef" for c in dependency_digest))):
        raise ValueError("scope.dependency_digest must be a SHA256 digest or null")
    nodes = _rows(snapshot, "nodes")
    edges = _rows(snapshot, "edges")
    facts = _rows(snapshot, "facts")
    evidence = _rows(snapshot, "evidence")
    coverage = _rows(snapshot, "coverage")
    ids = set()
    for node in nodes:
        _text(node.get("id"), "node.id")
        if node["id"] in ids:
            raise ValueError(f"duplicate node ID: {node['id']}")
        ids.add(node["id"])
        if node.get("kind") not in NODE_KINDS or not isinstance(node.get("attributes", {}), dict):
            raise ValueError("invalid node kind or attributes")
    if scope["app"] not in ids:
        raise ValueError("application node is missing")
    evidence_ids = set()
    evidence_types = {}
    for item in evidence:
        _text(item.get("id"), "evidence.id")
        if item["id"] in evidence_ids:
            raise ValueError(f"duplicate evidence ID: {item['id']}")
        evidence_ids.add(item["id"])
        evidence_types[item["id"]] = item.get("type")
        if item.get("type") not in {"source", "inventory", "controlled_test"}:
            raise ValueError("invalid evidence type")
        _text(item.get("locator"), "evidence.locator")
        if item["type"] != "source":
            evidence_scope = item.get("scope", {})
            # Stale attestations remain inspectable provenance, but cannot be
            # used to determine any fact in this build/profile.
            referenced = any(item["id"] in f.get("evidence_ids", []) for f in facts)
            fields = ("app", "revision", "profile", "source_digest", "config_digest", "dependency_digest", "adapter_version")
            if any(k not in evidence_scope for k in fields):
                raise ValueError("external evidence requires full source/config/dependency/adapter scope")
            if referenced and any(evidence_scope[k] != scope[k] for k in fields):
                raise ValueError("fact relies on evidence for a different scope")
            if item["type"] == "controlled_test":
                _text(item.get("scenario_id"), "controlled_test.scenario_id")
    for row in nodes + edges + facts + coverage:
        refs = row.get("evidence_ids", [])
        if not isinstance(refs, list) or any(not isinstance(r, str) or r not in evidence_ids for r in refs):
            raise ValueError("dangling or invalid evidence reference")
    seen_edges = set()
    for edge in edges:
        if edge.get("source") not in ids or edge.get("target") not in ids:
            raise ValueError("edge references a missing node")
        if edge.get("relation") not in RELATIONS or not isinstance(edge.get("attributes", {}), dict):
            raise ValueError("invalid edge relation or attributes")
        key = canonical_json({k: v for k, v in edge.items() if k != "evidence_ids"})
        if key in seen_edges:
            raise ValueError("duplicate semantic edge")
        seen_edges.add(key)
    by_id = {n["id"]: n for n in nodes}
    gated = {e["source"] for e in edges if e["relation"] == "requires_approval"}
    for node in nodes:
        attrs = node.get("attributes", {})
        if node["kind"] == "tool" and "gated" in attrs:
            if type(attrs["gated"]) is not bool or attrs["gated"] != (node["id"] in gated):
                raise ValueError("tool gated attribute disagrees with approval relationships")
    for fact in facts:
        if fact.get("subject") not in ids or fact.get("object") not in ids:
            raise ValueError("fact references a missing node")
        if fact.get("predicate") not in PREDICATES or fact.get("kind") not in FACT_KINDS or fact.get("status") not in FACT_STATUSES:
            raise ValueError("invalid fact predicate, kind or status")
        required_type = {"declared": "source", "inventory": "inventory", "observed": "controlled_test"}[fact["kind"]]
        refs = fact.get("evidence_ids", [])
        if fact["status"] != "unknown" and not refs:
            raise ValueError("determined facts require evidence")
        if any(evidence_types[r] != required_type for r in refs):
            raise ValueError("fact kind and evidence type disagree")
        admitted = {"declared": {"registers_tool", "requires_approval", "may_write"},
                    "inventory": {"loaded_tool", "configured_host"},
                    "observed": PREDICATES - {"registers_tool", "requires_approval", "may_write", "loaded_tool", "configured_host"}}
        if fact["predicate"] not in admitted[fact["kind"]]:
            raise ValueError("evidence kind cannot establish this predicate")
        subject_kind, object_kind = by_id[fact["subject"]]["kind"], by_id[fact["object"]]["kind"]
        predicate = fact["predicate"]
        if predicate in {"registers_tool", "loaded_tool"}:
            compatible = subject_kind in {"agent", "graph"} and object_kind == "tool"
        elif predicate == "requires_approval":
            compatible = subject_kind == "tool" and fact["subject"] == fact["object"]
        elif predicate == "configured_host":
            compatible = subject_kind in {"application", "agent", "graph"} and object_kind == "host"
        elif predicate.startswith("host_"):
            compatible = subject_kind == "host" and object_kind == "tool"
        else:
            compatible = subject_kind == "tool" and object_kind == "state_target"
        if not compatible:
            raise ValueError("fact predicate has incompatible node types")
        if fact["kind"] == "declared" and fact["status"] != "unknown":
            present = (fact["subject"] in gated) if predicate == "requires_approval" else any(
                e["source"] == fact["subject"] and e["target"] == fact["object"] and e["relation"] == predicate
                for e in edges)
            if present != (fact["status"] == "present"):
                raise ValueError("declared fact disagrees with the typed graph")
    for gap in coverage:
        if gap.get("status") not in {"complete", "unknown"}:
            raise ValueError("invalid coverage status")
        _text(gap.get("area"), "coverage.area")
        _text(gap.get("reason"), "coverage.reason")
    # Enforce JSON values, reject NaN, and cap recursion through json's own checks.
    canonical_json(snapshot)
    if verify_identity:
        if snapshot.get("semantic_fingerprint") != fingerprint(snapshot):
            raise ValueError("snapshot semantic fingerprint does not match its graph")
        if snapshot.get("formula") != project_formula(snapshot):
            raise ValueError("snapshot formula does not match its graph projection")
    return snapshot


def finalize(snapshot: dict) -> dict:
    for key in ("nodes", "edges", "facts", "evidence", "coverage"):
        snapshot[key] = sorted(snapshot.get(key, []), key=canonical_json)
    validate_snapshot(snapshot, verify_identity=False)
    snapshot["formula"] = project_formula(snapshot)
    snapshot["semantic_fingerprint"] = fingerprint(snapshot)
    return validate_snapshot(snapshot)
