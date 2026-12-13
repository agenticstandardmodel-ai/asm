"""The application snapshot projects through the original ASM notation model."""

import copy
import json

import pytest

from asm.boundary import Delegation, InputBoundary
from asm.graph import StructuralGraph
from asm.snapshot import snapshot
from asm.snapshot.evidence import import_evidence
from asm.snapshot.model import fingerprint, project_formula, project_graph, project_identity


MAIN = "theory:main"
CHILD = MAIN + ":reviewer"
TOOL = MAIN + ":tool:save_note"


@pytest.fixture
def source_snapshot(tmp_path):
    (tmp_path / "storage.py").write_text("records = []\n")
    (tmp_path / "agent.py").write_text('''from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
from storage import records

def save_note(text: str):
    records.append(text)
    return "saved"

agent = create_deep_agent(model="fake", tools=[save_note],
    interrupt_on={"save_note": {"allowed_decisions": ["approve", "reject"]}},
    backend=FilesystemBackend(root_dir="/workspace"),
    subagents=[{"name": "reviewer", "description": "Review", "system_prompt": "Review",
                "tools": [save_note], "interrupt_on": {"save_note": False}}])
''')
    return snapshot(tmp_path, {
        "application": {"id": "theory", "profile": "test", "entrypoints": {"main": "agent.py:agent"}},
        "targets": {"record": {"symbol": "storage.py:records"}},
        "host": {"id": "local"},
    })


def test_source_projection_preserves_existing_formula_and_boundary_types(source_snapshot):
    identity = project_identity(source_snapshot)
    assert identity.kind == "effective"
    assert identity.source == "ASM source projection (partial; selected entries)"
    assert identity[MAIN].notation() == "E_s-(G_c·W_m·W_s·(W_t+E_x)[gated]·(C_t+E_x))"
    assert identity[CHILD].notation() == "E_s-(G_c·W_m·(W_t+E_x)·(C_t+E_x))"
    formulas = {owner: composite.notation() for owner, composite in identity.composites.items()}
    assert formulas == source_snapshot["formula"] == project_formula(source_snapshot)
    assert identity[MAIN].input_boundaries == [InputBoundary()]
    assert identity[MAIN].input_boundaries[0].notation() == "I_ext→E_s"
    assert identity[MAIN].metadata["input_boundary_basis"] == "configured_entrypoint"
    assert identity[CHILD].input_boundaries == []
    assert identity.delegations == [Delegation(MAIN, CHILD)]
    assert identity.delegations[0].notation() == MAIN + "─A_2→" + CHILD
    assert not identity.complete
    assert "DEEPAGENTS_IMPLICIT_HARNESS_NOT_EXPANDED" in {d.reason for d in identity.diagnostics}


def test_theoretical_drawing_uses_same_identity_and_retains_delegation_and_input(source_snapshot):
    graph = project_graph(source_snapshot)
    original_path = StructuralGraph.from_identity(project_identity(source_snapshot))
    assert graph.to_json_dict() == original_path.to_json_dict()
    assert graph.g.has_edge(MAIN + ":I_ext", MAIN + ":E_s")
    assert any(source == MAIN + ":E_s" and target == CHILD + ":E_s" and
               attrs["kind"] == "delegates" and attrs["label"] == "A_2"
               for source, target, attrs in graph.g.edges(data=True))
    assert graph.gated_nodes() == [MAIN + ":W_t+E_x"]
    assert "-.A2.->" in graph.to_mermaid()
    assert 'label="A_2"' in graph.to_dot()
    assert "I_ext" in graph.to_mermaid()


def test_backend_and_application_membership_do_not_invent_containment(source_snapshot):
    assert any(edge["relation"] == "uses_backend" for edge in source_snapshot["edges"])
    assert any(edge["relation"] == "contains" for edge in source_snapshot["edges"])
    identity = project_identity(source_snapshot)
    assert all("⟨" not in composite.notation() for composite in identity)
    assert project_graph(source_snapshot).contained_nodes() == []


def test_application_policy_fingerprint_is_distinct_from_projected_asm_identity(source_snapshot):
    changed = copy.deepcopy(source_snapshot)
    rule = next(node for node in changed["nodes"] if node["kind"] == "approval_rule")
    rule["attributes"]["rules"][0]["allowed_decisions"].append("edit")
    assert fingerprint(changed) != fingerprint(source_snapshot)
    assert project_identity(changed).to_dict() == project_identity(source_snapshot).to_dict()


def test_observations_and_runtime_coverage_do_not_change_source_identity(source_snapshot, tmp_path):
    evidence = {
        "schema_version": "1", "type": "controlled_test", "evidence_id": "approval-observation",
        "scenario_id": "approve", "scope": {key: source_snapshot["scope"][key] for key in (
            "app", "revision", "profile", "source_digest", "config_digest", "dependency_digest", "adapter_version",
        )},
        "facts": [
            {"subject": "theory:host:local", "predicate": "host_returns_decision", "object": TOOL, "status": "present"},
            {"subject": TOOL, "predicate": "approved_write", "object": "theory:target:record", "status": "unknown"},
        ],
    }
    path = tmp_path / "observation.json"
    path.write_text(json.dumps(evidence))
    enriched = import_evidence(source_snapshot, [path])
    assert any(gap["area"] == "outcome" for gap in enriched["coverage"])
    assert any(gap["reason"] == "HOST_EVIDENCE_SCENARIO_SCOPED" for gap in enriched["coverage"])
    assert project_identity(enriched).to_dict() == project_identity(source_snapshot).to_dict()
    assert project_graph(enriched).to_json_dict() == project_graph(source_snapshot).to_json_dict()


def test_entry_boundaries_are_stable_and_are_not_guessed_without_scope(source_snapshot):
    reordered = copy.deepcopy(source_snapshot)
    reordered["nodes"].reverse()
    reordered["edges"].reverse()
    reordered["coverage"].reverse()
    assert project_identity(reordered).to_dict() == project_identity(source_snapshot).to_dict()
    del reordered["scope"]
    identity = project_identity(reordered)
    assert all(not composite.input_boundaries for composite in identity)
    assert any(d.reason == "ENTRYPOINT_SCOPE_NOT_AVAILABLE" for d in identity.diagnostics)


def test_unprojected_routing_is_reported_without_inventing_action_selection(source_snapshot):
    source_snapshot["edges"].append({"source": MAIN, "target": CHILD, "relation": "routes_to"})
    identity = project_identity(source_snapshot)
    assert any(d.reason == "APPLICATION_ROUTING_NOT_PROJECTED" for d in identity.diagnostics)
    assert all("A_s" not in {element.symbol for element in composite.formula.elements()} for composite in identity)


def test_unrecognized_entry_has_diagnostics_without_invented_elements(tmp_path):
    (tmp_path / "host.py").write_text("class Host:\n    pass\n")
    result = snapshot(tmp_path, {"application": {
        "id": "unknown", "entrypoints": {"entry": "host.py:Host"}}})
    assert result["formula"] == {}
    identity = project_identity(result)
    assert identity.composites == {}
    assert not identity.complete
    assert {d.reason for d in identity.diagnostics} >= {
        "UNSUPPORTED_COMPONENT", "ENTRYPOINT_NOT_PROJECTED"}
    assert project_graph(result).g.number_of_nodes() == 0
