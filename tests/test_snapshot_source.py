"""Independent source oracles for the explicitly supported application patterns."""

from pathlib import Path

import pytest

from asm.snapshot import snapshot as application_snapshot
from asm.snapshot.compare import compare_snapshots
from asm.snapshot.source import build_source_graph
from asm.snapshot.model import fingerprint, project_formula


def snapshot(tmp_path, files, entry="agent.py:agent", targets=None):
    for name, content in files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    config = {"application": {"id": "tracker", "profile": "test", "entrypoints": {"main": entry}},
              "targets": targets or {}}
    return build_source_graph(tmp_path, config)


def facts(data, predicate):
    return [(f["subject"], f["object"], f["status"]) for f in data["facts"] if f["predicate"] == predicate]


AGENT = '''from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool
from storage import records

@tool("track_application")
def record(application: str):
    records.append(application)
    return "tracked"

decoy = create_agent(model="fake", tools=[])
agent = create_agent(model="fake", tools=[record], middleware=[
    HumanInTheLoopMiddleware(interrupt_on={"track_application": True})])
'''
TARGETS = {"application_record": {"symbol": "storage.py:records", "kind": "application_record"}}


def test_entrypoint_selects_intended_constructor_and_records_independent_facts(tmp_path):
    data = snapshot(tmp_path, {"agent.py": AGENT, "storage.py": "records = []\n"}, targets=TARGETS)
    action = "tracker:main:tool:track_application"
    assert facts(data, "registers_tool") == [("tracker:main", action, "present")]
    assert facts(data, "requires_approval") == [(action, action, "present")]
    assert facts(data, "may_write") == [(action, "tracker:target:application_record", "present")]
    assert all(not e["locator"].startswith("/") for e in data["evidence"])
    assert {c["reason"] for c in data["coverage"]} >= {"NO_HOST_EVIDENCE"}


def semantic_source(data):
    return {key: [{k: v for k, v in item.items() if k != "evidence_ids"} for item in data[key]]
            for key in ("nodes", "edges", "facts")}


def test_file_move_and_import_alias_preserve_logical_graph(tmp_path):
    common = {"storage.py": "records = []\n"}
    base = snapshot(tmp_path / "base", {**common, "agent.py": AGENT}, targets=TARGETS)
    moved = '''from langchain.agents import create_agent as make
from langchain.agents.middleware import HumanInTheLoopMiddleware as Approval
from package.actions import record as renamed
agent = make(model="fake", tools=[renamed], middleware=[
    Approval(interrupt_on={"track_application": True})])
'''
    tool = '''from langchain_core.tools import tool as expose
from storage import records as sink
@expose("track_application")
def record(application: str):
    sink.append(application)
    return "tracked"
'''
    head = snapshot(tmp_path / "head", {**common, "agent.py": moved, "package/actions.py": tool,
                                      "package/__init__.py": ""}, targets=TARGETS)
    assert semantic_source(base) == semantic_source(head)
    assert {e["locator"] for e in base["evidence"]} != {e["locator"] for e in head["evidence"]}


def test_gate_and_write_removals_are_independent(tmp_path):
    action = "tracker:main:tool:track_application"
    ungated = snapshot(tmp_path / "gate", {"agent.py": AGENT.replace('"track_application": True', '"track_application": False'),
                                          "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(ungated, "requires_approval") == [(action, action, "absent")]
    assert facts(ungated, "may_write")[0][-1] == "present"
    no_write = snapshot(tmp_path / "write", {"agent.py": AGENT.replace("    records.append(application)\n", ""),
                                            "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(no_write, "requires_approval") == [(action, action, "present")]
    assert facts(no_write, "may_write")[0][-1] == "absent"


@pytest.mark.parametrize("value", ["1", '"yes"', "{}", '{"allowed_decisions": []}',
                                   '{"allowed_decisions": ["approve"], "when": predicate}', "dynamic"])
def test_invalid_or_conditional_policy_never_proves_gate(tmp_path, value):
    source = AGENT.replace('"track_application": True', '"track_application": ' + value)
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "requires_approval")[0][-1] == "unknown"


def test_valid_literal_approval_configuration(tmp_path):
    source = AGENT.replace('"track_application": True', '"track_application": {"allowed_decisions": ["approve", "reject"]}')
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "requires_approval")[0][-1] == "present"


def test_allowed_decisions_change_graph_identity_without_changing_formula(tmp_path):
    before = AGENT.replace('"track_application": True',
                           '"track_application": {"allowed_decisions": ["approve", "reject"]}')
    after = before.replace('["approve", "reject"]', '["approve", "edit", "reject"]')
    base = snapshot(tmp_path / "base", {"agent.py": before, "storage.py": "records = []\n"}, targets=TARGETS)
    head = snapshot(tmp_path / "head", {"agent.py": after, "storage.py": "records = []\n"}, targets=TARGETS)
    assert fingerprint(base) != fingerprint(head)
    assert project_formula(base) == project_formula(head)
    rules = next(n["attributes"]["rules"] for n in head["nodes"] if n["kind"] == "approval_rule")
    assert rules == [{"configuration": "explicit", "allowed_decisions": ["approve", "edit", "reject"]}]


def test_interrupt_mode_change_graph_identity_without_changing_formula(tmp_path):
    before = AGENT.replace('True})])', 'True}, interrupt_mode="batched")])')
    after = before.replace('interrupt_mode="batched"', 'interrupt_mode="per_call"')
    base = snapshot(tmp_path / "base", {"agent.py": before, "storage.py": "records = []\n"}, targets=TARGETS)
    head = snapshot(tmp_path / "head", {"agent.py": after, "storage.py": "records = []\n"}, targets=TARGETS)
    assert fingerprint(base) != fingerprint(head)
    assert project_formula(base) == project_formula(head)
    rules = next(n["attributes"]["rules"] for n in head["nodes"] if n["kind"] == "approval_rule")
    assert rules == [{"configuration": "boolean_default", "interrupt_mode": "per_call"}]


def test_independent_approval_rules_are_preserved_and_sorted(tmp_path):
    one = 'HumanInTheLoopMiddleware(interrupt_on={"track_application": True})'
    two = 'HumanInTheLoopMiddleware(interrupt_on={"track_application": {"allowed_decisions": ["reject", "approve"]}}, interrupt_mode="per_call")'
    base_source = AGENT.replace(one, one + ", " + two)
    head_source = AGENT.replace(one, two + ", " + one)
    base = snapshot(tmp_path / "base", {"agent.py": base_source, "storage.py": "records = []\n"}, targets=TARGETS)
    head = snapshot(tmp_path / "head", {"agent.py": head_source, "storage.py": "records = []\n"}, targets=TARGETS)
    rules = next(n["attributes"]["rules"] for n in base["nodes"] if n["kind"] == "approval_rule")
    assert len(rules) == 2
    assert {r["configuration"] for r in rules} == {"boolean_default", "explicit"}
    assert fingerprint(base) == fingerprint(head)


def test_approval_choice_order_and_description_are_not_semantic_or_exported(tmp_path):
    before = AGENT.replace('"track_application": True',
                           '"track_application": {"allowed_decisions": ["reject", "approve"], "description": "private customer payload"}')
    after = before.replace('["reject", "approve"]', '["approve", "reject"]').replace("private customer payload", "different secret")
    base = snapshot(tmp_path / "base", {"agent.py": before, "storage.py": "records = []\n"}, targets=TARGETS)
    head = snapshot(tmp_path / "head", {"agent.py": after, "storage.py": "records = []\n"}, targets=TARGETS)
    assert fingerprint(base) == fingerprint(head)
    assert "private customer payload" not in str(base)
    assert "different secret" not in str(head)


@pytest.mark.parametrize("mode", ["runtime_mode", '"unsupported"', "[]"])
def test_unknown_interrupt_mode_is_not_an_invented_gate_mode(tmp_path, mode):
    source = AGENT.replace('True})])', f'True}}, interrupt_mode={mode})])')
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "requires_approval")[0][-1] == "unknown"
    assert any(c["reason"] == "UNRESOLVED_INTERRUPT_MODE" for c in data["coverage"])
    assert not any(n["kind"] == "approval_rule" for n in data["nodes"])


def test_unmodeled_middleware_and_dynamic_tools_do_not_close_inventory(tmp_path):
    source = AGENT.replace("tools=[record]", "tools=[record, *dynamic()]").replace(
        "HumanInTheLoopMiddleware(interrupt_on={\"track_application\": True})", "CustomMiddleware()")
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "requires_approval")[0][-1] == "unknown"
    assert any(c["area"] == "tools" and c["status"] == "unknown" for c in data["coverage"])


def test_false_gate_entry_does_not_prove_absence_with_unknown_middleware(tmp_path):
    source = AGENT.replace('"track_application": True', '"track_application": False').replace(
        'False})])', 'False}), CustomMiddleware()])')
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "requires_approval")[0][-1] == "unknown"


def test_opaque_effect_does_not_become_no_write(tmp_path):
    source = AGENT.replace("records.append(application)", "opaque(application)")
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "may_write")[0][-1] == "unknown"


def test_local_shadowing_does_not_attribute_write_to_global_target(tmp_path):
    source = AGENT.replace("    records.append(application)", "    records = []\n    records.append(application)")
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "may_write")[0][-1] == "unknown"


def test_no_execution_and_no_basename_constructor_spoofing(tmp_path):
    marker = tmp_path / "should_not_exist"
    source = f'''raise RuntimeError("must never import")
open({str(marker)!r}, "w").write("executed")
def create_agent(**kwargs):
    return None
agent = create_agent(tools=[])
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert not marker.exists()
    assert data["frameworks"] == []
    assert any(c["reason"] == "UNSUPPORTED_COMPONENT" for c in data["coverage"])


def test_local_framework_shadow_is_not_trusted(tmp_path):
    data = snapshot(tmp_path, {"agent.py": "from langchain.agents import create_agent\nagent=create_agent(tools=[])\n",
                               "langchain/__init__.py": "", "langchain/agents.py": "def create_agent(**kwargs): pass\n"})
    assert data["frameworks"] == []


def test_constructor_reexport_and_imported_literal_lists(tmp_path):
    data = snapshot(tmp_path, {
        "agent.py": "from config import make, TOOLS\nagent = make('fake', tools=TOOLS)\n",
        "config.py": "from langchain.agents import create_agent as make\nfrom actions import read_note\nTOOLS = [read_note]\n",
        "actions.py": "def read_note():\n    return 'note'\n",
    })
    assert data["frameworks"] == ["langchain"]
    assert facts(data, "registers_tool") == [("tracker:main", "tracker:main:tool:read_note", "present")]


def test_mutated_list_or_policy_is_incomplete(tmp_path):
    source = '''from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
def save_note(): return None
TOOLS = [save_note]
TOOLS.append(hidden)
POLICY = {"save_note": True}
POLICY["save_note"] = dynamic
agent = create_agent("fake", tools=TOOLS, middleware=[HumanInTheLoopMiddleware(interrupt_on=POLICY)])
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "registers_tool") == []
    assert any(c["area"] == "tools" and c["status"] == "unknown" for c in data["coverage"])


def test_imported_list_mutation_cannot_keep_a_false_positive_registration(tmp_path):
    data = snapshot(tmp_path, {
        "agent.py": "from langchain.agents import create_agent\nfrom config import TOOLS\nTOOLS.clear()\nagent=create_agent('fake', tools=TOOLS)\n",
        "config.py": "def save_note(): return None\nTOOLS=[save_note]\n",
    })
    assert facts(data, "registers_tool") == []
    assert any(c["area"] == "tools" and c["status"] == "unknown" for c in data["coverage"])


@pytest.mark.parametrize("statement", ["records['x'] = application", "del records['x']", "records.attr = application"])
def test_assignment_to_configured_sink_is_never_reported_absent(tmp_path, statement):
    source = AGENT.replace("records.append(application)", statement)
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = {}\n"}, targets=TARGETS)
    assert facts(data, "may_write")[0][-1] in {"present", "unknown"}


def test_factory_side_effects_prevent_closed_construction_claim(tmp_path):
    data = snapshot(tmp_path, {"agent.py": '''from langchain.agents import create_agent
TOOLS=[]
def build():
    mutate(TOOLS)
    return create_agent("fake", tools=TOOLS)
'''}, entry="agent.py:build")
    assert any(c["reason"] == "FACTORY_SIDE_EFFECTS_NOT_MODELED" for c in data["coverage"])


GRAPH = '''from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
def read_note(): return "note"
def reason(state): return state
builder = StateGraph(dict)
builder.add_node("reason", reason)
builder.add_node("tools", ToolNode([read_note]))
builder.add_edge(START, "reason")
builder.add_edge("reason", "tools")
builder.add_edge("tools", END)
graph = builder.compile()
'''


def test_native_graph_topology_and_tool_node(tmp_path):
    data = snapshot(tmp_path, {"agent.py": GRAPH}, entry="agent.py:graph")
    routes = {(e["source"], e["target"]) for e in data["edges"] if e["relation"] == "routes_to"}
    assert routes == {("tracker:main:__start__", "tracker:main:node:reason"),
                      ("tracker:main:node:reason", "tracker:main:node:tools"),
                      ("tracker:main:node:tools", "tracker:main:__end__")}
    assert facts(data, "registers_tool") == [("tracker:main:node:tools", "tracker:main:node:tools:tool:read_note", "present")]
    assert any(c["reason"] == "GRAPH_NODE_BODY_NOT_MODELED" for c in data["coverage"])


def compare_graph_sources(tmp_path, base_source, head_source):
    config = {"schema_version": "1", "application": {
        "id": "tracker", "profile": "test", "entrypoints": {"main": "agent.py:graph"}}}
    values = []
    for revision, source in (("base", base_source), ("head", head_source)):
        root = tmp_path / revision
        root.mkdir()
        (root / "agent.py").write_text(source)
        values.append(application_snapshot(root, config, revision=revision))
    return *values, compare_snapshots(*values, fail_on_drift=True)


def test_literal_route_to_opaque_command_refactor_cannot_prove_route_removal(tmp_path):
    base = '''from typing import Literal
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
def first(state): return {}
def second(state): return {}
builder = StateGraph(dict)
builder.add_node("first", first)
builder.add_node("second", second)
builder.add_edge(START, "first")
builder.add_edge("first", "second")
builder.add_edge("second", END)
graph = builder.compile()
'''
    head = base.replace('def first(state): return {}',
                        'def first(state) -> Command[Literal["second"]]:\n    return Command(goto="second")')
    head = head.replace('builder.add_edge("first", "second")\n', "")
    before, after, report = compare_graph_sources(tmp_path, base, head)
    removed = report["changes"]["edges"]["removed"]
    assert len(removed) == 1
    assert (removed[0]["source"], removed[0]["target"], removed[0]["relation"]) == (
        "tracker:main:node:first", "tracker:main:node:second", "routes_to")
    assert removed[0]["determination"] == "unknown"
    assert "GRAPH_NODE_RETURN_ROUTING_NOT_MODELED" in removed[0]["reasons"]
    assert report["comparison_status"] == "unknown"
    assert report["drifted"] is False
    assert report["exit_code"] == 3
    for data in (before, after):
        graph = next(n for n in data["nodes"] if n["id"] == "tracker:main")
        assert graph["kind"] == "graph"
        assert graph["attributes"]["constructor"] == "StateGraph"
        routes = {(e["source"], e["target"]) for e in data["edges"] if e["relation"] == "routes_to"}
        assert routes >= {("tracker:main:__start__", "tracker:main:node:first"),
                          ("tracker:main:node:second", "tracker:main:__end__")}
        assert not any(c["subject"] == "tracker:main" and c["area"] == "routing" and
                       c["status"] == "complete" for c in data["coverage"])
    assert report["fingerprints_differ"] is True


def test_nested_graph_parent_command_keeps_enclosing_routing_unknown(tmp_path):
    base = '''from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
def leave(state): return {}
def finish(state): return {}
inner = StateGraph(dict)
inner.add_node("leave", leave)
inner.add_edge(START, "leave")
inner.add_edge("leave", END)
child = inner.compile()
builder = StateGraph(dict)
builder.add_node("child", child)
builder.add_node("finish", finish)
builder.add_edge(START, "child")
builder.add_edge("child", "finish")
builder.add_edge("finish", END)
graph = builder.compile()
'''
    head = base.replace('def leave(state): return {}',
                        'def leave(state): return Command(goto="finish", graph=Command.PARENT)')
    head = head.replace('builder.add_edge("child", "finish")\n', "")
    before, after, report = compare_graph_sources(tmp_path, base, head)
    assert report["exit_code"] == 3
    assert report["comparison_status"] == "unknown"
    assert report["drifted"] is False
    removed = report["changes"]["edges"]["removed"]
    assert len(removed) == 1 and removed[0]["determination"] == "unknown"
    for data in (before, after):
        for owner in ("tracker:main", "tracker:main:node:child"):
            assert any(n["id"] == owner and n["kind"] == "graph" for n in data["nodes"])
            assert any(c["subject"] == owner and c["area"] == "routing" and
                       c["reason"] == "GRAPH_NODE_RETURN_ROUTING_NOT_MODELED" and
                       c["status"] == "unknown" for c in data["coverage"])
            assert not any(c["subject"] == owner and c["area"] == "routing" and
                           c["status"] == "complete" for c in data["coverage"])
        assert any(e["source"] == "tracker:main:node:child:node:leave" and
                   e["target"] == "tracker:main:node:child:__end__" and
                   e["relation"] == "routes_to" for e in data["edges"])


@pytest.mark.parametrize("action", ["unknown_action", "ToolNode([read_note])"])
def test_graph_unknown_actions_and_tool_results_do_not_close_routing(tmp_path, action):
    source = '''from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
def read_note(): return "note"
builder = StateGraph(dict)
builder.add_node("action", ACTION)
builder.add_edge(START, "action")
builder.add_edge("action", END)
graph = builder.compile()
'''.replace("ACTION", action)
    data = snapshot(tmp_path, {"agent.py": source}, entry="agent.py:graph")
    assert len([e for e in data["edges"] if e["relation"] == "routes_to"]) == 2
    for owner in ("tracker:main", "tracker:main:node:action"):
        assert any(c["subject"] == owner and c["area"] == "routing" and
                   c["reason"] == "GRAPH_NODE_RETURN_ROUTING_NOT_MODELED" and
                   c["status"] == "unknown" for c in data["coverage"])
    assert not any(c["subject"] == "tracker:main" and c["area"] == "routing" and
                   c["status"] == "complete" for c in data["coverage"])
    if action.startswith("ToolNode"):
        assert facts(data, "registers_tool") == [
            ("tracker:main:node:action", "tracker:main:node:action:tool:read_note", "present")]


@pytest.mark.parametrize("wrapper_keyword", ["wrap_tool_call", "awrap_tool_call"])
def test_tool_node_wrapper_cannot_establish_absent_approval(tmp_path, wrapper_keyword):
    source = '''from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt
def save_note(): return "saved"
def review(request, execute):
    decision = interrupt("Approve?")
    return execute(request) if decision else None
agent = ToolNode([save_note], WRAPPER=review)
'''.replace("WRAPPER", wrapper_keyword)
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "registers_tool") == [("tracker:main", "tracker:main:tool:save_note", "present")]
    assert facts(data, "requires_approval") == [("tracker:main:tool:save_note", "tracker:main:tool:save_note", "unknown")]
    assert {c["reason"] for c in data["coverage"]} >= {
        "TOOL_NODE_APPROVAL_PATH_NOT_MODELED", "TOOL_NODE_EXECUTION_WRAPPER_NOT_MODELED"}


def test_graph_preceding_interrupt_does_not_make_tool_node_approval_absent(tmp_path):
    source = GRAPH.replace("from langgraph.prebuilt import ToolNode", "from langgraph.prebuilt import ToolNode\nfrom langgraph.types import interrupt").replace(
        "def reason(state): return state", "def reason(state):\n    interrupt('Approve?')\n    return state")
    data = snapshot(tmp_path, {"agent.py": source}, entry="agent.py:graph")
    assert facts(data, "requires_approval") == [("tracker:main:node:tools:tool:read_note", "tracker:main:node:tools:tool:read_note", "unknown")]
    assert any(c["reason"] == "TOOL_NODE_APPROVAL_PATH_NOT_MODELED" for c in data["coverage"])


def test_conditional_routes_preserve_labels_but_do_not_prove_condition(tmp_path):
    source = GRAPH.replace('builder.add_edge("reason", "tools")',
                           'builder.add_conditional_edges("reason", route, {"call": "tools", "finish": END})')
    data = snapshot(tmp_path, {"agent.py": source}, entry="agent.py:graph")
    assert {e["attributes"]["condition"] for e in data["edges"] if "condition" in e["attributes"]} == {"call", "finish"}
    assert any(c["reason"] == "ROUTE_DECISION_BODY_NOT_MODELED" for c in data["coverage"])


def test_unknown_graph_join_or_dynamic_mutation_is_reported(tmp_path):
    source = GRAPH.replace('builder.add_edge("reason", "tools")', 'builder.add_edge(["reason"], "tools")')
    source += '\nfor n in dynamic_nodes:\n    builder.add_node(n, reason)\n'
    data = snapshot(tmp_path, {"agent.py": source}, entry="agent.py:graph")
    assert {c["reason"] for c in data["coverage"]} >= {"UNRESOLVED_GRAPH_EDGE", "DYNAMIC_GRAPH_MUTATION"}


def test_deep_agents_delegation_preserves_child_policy_override_and_backend_identity(tmp_path):
    source = '''from deepagents import create_deep_agent
from deepagents.backends import FilesystemBackend
def save_note(): return "saved"
agent = create_deep_agent(model="fake", tools=[save_note], interrupt_on={"save_note": True},
    backend=FilesystemBackend(root_dir="/private/path"), subagents=[
        {"name": "reviewer", "description": "review", "system_prompt": "review", "tools": [save_note],
         "interrupt_on": {"save_note": False}}])
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert ("tracker:main:tool:save_note", "tracker:main:tool:save_note", "present") in facts(data, "requires_approval")
    assert ("tracker:main:reviewer:tool:save_note", "tracker:main:reviewer:tool:save_note", "absent") in facts(data, "requires_approval")
    assert any(e["relation"] == "delegates_to" and e["target"] == "tracker:main:reviewer" for e in data["edges"])
    assert "/private/path" not in str(data)
    assert any(c["reason"] == "DEEPAGENTS_IMPLICIT_HARNESS_NOT_EXPANDED" for c in data["coverage"])


def test_simple_factory_return_is_analyzed_without_calling_it(tmp_path):
    source = '''from langchain.agents import create_agent
def read_note(): return "note"
def build():
    agent = create_agent("fake", tools=[read_note])
    return agent
'''
    data = snapshot(tmp_path, {"agent.py": source}, entry="agent.py:build")
    assert facts(data, "registers_tool") == [("tracker:main", "tracker:main:tool:read_note", "present")]


def test_symlink_outside_root_is_not_read(tmp_path):
    external = tmp_path / "outside.py"
    external.write_text("private_payload = 'must not export'\n")
    root = tmp_path / "root"
    root.mkdir()
    (root / "agent.py").symlink_to(external)
    data = snapshot(root, {}, entry="agent.py:agent")
    assert "must not export" not in str(data)
    assert data["files"] == []
    assert any(c["reason"] == "ENTRYPOINT_NOT_READABLE" for c in data["coverage"])


def test_property_or_operator_effects_cannot_establish_no_write(tmp_path):
    source = AGENT.replace("    records.append(application)\n    return \"tracked\"", "    return writer.value")
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "may_write")[0][-1] == "unknown"


def test_supported_write_outweighs_misleading_read_tool_name(tmp_path):
    source = AGENT.replace("track_application", "read_note")
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    tool = next(n for n in data["nodes"] if n["kind"] == "tool")
    assert tool["attributes"]["operation"] == "W_t"
    assert facts(data, "may_write")[0][-1] == "present"
    assert not any(c["reason"] == "HEURISTIC_OPERATION_REQUIRES_REVIEW" for c in data["coverage"])


def test_return_in_constant_branch_excludes_unreachable_write(tmp_path):
    source = AGENT.replace("    records.append(application)", '    if True:\n        return "done"\n    records.append(application)')
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "may_write")[0][-1] == "absent"


def test_deepagents_only_interrupt_argument_cannot_gate_langchain(tmp_path):
    source = '''from langchain.agents import create_agent
def save_note(): return "done"
agent = create_agent("fake", tools=[save_note], interrupt_on={"save_note": True})
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "requires_approval")[0][-1] == "unknown"
    assert any(c["reason"] == "UNSUPPORTED_INTERRUPT_ARGUMENT" for c in data["coverage"])


def test_global_mutation_through_parameterless_call_does_not_prove_inventory(tmp_path):
    source = '''from langchain.agents import create_agent
def save_note(): return "done"
TOOLS = [save_note]
def mutate(): TOOLS.clear()
mutate()
agent = create_agent("fake", tools=TOOLS)
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "registers_tool") == []
    assert any(c["area"] == "tools" and c["status"] == "unknown" for c in data["coverage"])


def test_assigned_local_mutator_does_not_prove_inventory(tmp_path):
    source = '''from langchain.agents import create_agent
def save_note(): return "done"
TOOLS = [save_note]
def mutate(): TOOLS.clear()
ignored = mutate()
agent = create_agent("fake", tools=TOOLS)
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "registers_tool") == []
    assert any(c["area"] == "tools" and c["status"] == "unknown" for c in data["coverage"])


def test_custom_append_method_is_not_a_known_record_sink(tmp_path):
    data = snapshot(tmp_path, {"agent.py": AGENT,
                               "storage.py": "class Sink:\n    def append(self, value): pass\nrecords = Sink()\n"}, targets=TARGETS)
    assert facts(data, "may_write")[0][-1] == "unknown"


def test_generator_concealing_sink_call_is_not_positive_write_evidence(tmp_path):
    source = AGENT.replace("    records.append(application)\n    return \"tracked\"",
                           "    return (records.append(x) for x in [])")
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "may_write")[0][-1] == "unknown"


def test_opaque_free_graph_mutator_prevents_topology_claims(tmp_path):
    source = GRAPH.replace("graph = builder.compile()", "configure(builder)\ngraph = builder.compile()")
    data = snapshot(tmp_path, {"agent.py": source}, entry="agent.py:graph")
    assert not any(e["relation"] == "routes_to" for e in data["edges"])
    assert any(c["reason"] == "OPAQUE_MODULE_INITIALIZATION" for c in data["coverage"])


FACTORY_APP = '''from functools import cache
from pathlib import Path
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool
import json

ROOT = Path(__file__).resolve().parents[2]
RECORDS = ROOT / "data" / "records.json"

def load_settings(): return Settings()
def load_instruction(): return "instruction"

@tool
def write_record(value: str):
    rows = json.loads(RECORDS.read_text())
    RECORDS.write_text(json.dumps([*rows, value]))
    return "stored"

def build(*, tools=None, checkpointer=None):
    settings = load_settings()
    instruction = load_instruction()
    if tools is None:
        tools = registry(settings)
    if checkpointer is None:
        checkpointer = saver(settings)
    return create_agent("fake", [*tools, write_record], middleware=[
        CustomMiddleware(instruction),
        HumanInTheLoopMiddleware(interrupt_on={"write_record": {"allowed_decisions": ["approve", "reject"]}})],
        checkpointer=checkpointer)

@cache
def agent():
    return build()
'''


def test_cached_factory_chain_preserves_literal_facts_inside_partial_assembly(tmp_path):
    data = snapshot(tmp_path, {"agent.py": FACTORY_APP}, targets={"record": {"symbol": "agent.py:RECORDS"}})
    action = "tracker:main:tool:write_record"
    assert facts(data, "registers_tool") == [("tracker:main", action, "present")]
    assert facts(data, "requires_approval") == [(action, action, "present")]
    assert facts(data, "may_write") == [(action, "tracker:target:record", "present")]
    tool = next(n for n in data["nodes"] if n["id"] == action)
    assert tool["attributes"]["operation"] == "W_t"
    assert tool["attributes"]["substrate"] == "F_s"
    assert {c["reason"] for c in data["coverage"]} >= {
        "UNRESOLVED_TOOL_INVENTORY", "UNMODELED_MIDDLEWARE", "UNRESOLVED_CALL_EFFECTS",
        "CHECKPOINTER_RETENTION_NOT_VERIFIED", "CONDITIONAL_FACTORY_BINDINGS_UNRESOLVED",
        "FACTORY_SIDE_EFFECTS_NOT_MODELED"}


def test_partial_factory_controls_do_not_force_unknown_effect_or_gate_to_absent(tmp_path):
    no_write = FACTORY_APP.replace("    RECORDS.write_text(json.dumps([*rows, value]))\n", "")
    no_gate = FACTORY_APP.replace('HumanInTheLoopMiddleware(interrupt_on={"write_record": {"allowed_decisions": ["approve", "reject"]}})', "OtherMiddleware()")
    target = {"record": {"symbol": "agent.py:RECORDS"}}
    without_write = snapshot(tmp_path / "write", {"agent.py": no_write}, targets=target)
    without_gate = snapshot(tmp_path / "gate", {"agent.py": no_gate}, targets=target)
    assert facts(without_write, "may_write")[0][-1] == "unknown"
    assert facts(without_write, "requires_approval")[0][-1] == "present"
    assert facts(without_gate, "requires_approval")[0][-1] == "unknown"
    assert facts(without_gate, "may_write")[0][-1] == "present"


@pytest.mark.parametrize("body", [
    '    if flag:\n        return create_agent("fake", tools=[])\n    return create_agent("fake", tools=[])',
    '    if flag:\n        return create_agent("fake", tools=[])',
    '    return agent()',
])
def test_factory_returns_and_recursion_are_bounded_unknowns(tmp_path, body):
    source = 'from langchain.agents import create_agent\ndef agent():\n' + body + '\n'
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "registers_tool") == []
    assert any(c["reason"] in {"FACTORY_RETURN_NOT_UNCONDITIONAL", "COMPONENT_CYCLE", "COMPONENT_DEPTH_LIMIT"}
               for c in data["coverage"])


def test_unknown_factory_decorator_does_not_expose_wrapped_constructor(tmp_path):
    source = '''from langchain.agents import create_agent
@unknown_decorator
def agent():
    return create_agent("fake", tools=[])
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert any(c["reason"] == "UNRESOLVED_FACTORY_DECORATOR" for c in data["coverage"])
    assert not data["frameworks"]


@pytest.mark.parametrize("decorator", ["cache(replace)", "cache()", "lru_cache(replace)",
                                        "lru_cache(**options)", "lru_cache(typed=dynamic)"])
def test_cache_decorator_calls_cannot_replace_the_selected_factory(tmp_path, decorator):
    source = '''from functools import cache, lru_cache
from langchain.agents import create_agent
def replace(function): return None
@DECORATOR
def agent():
    return create_agent("fake", tools=[])
'''.replace("DECORATOR", decorator)
    data = snapshot(tmp_path, {"agent.py": source})
    assert any(c["reason"] == "UNRESOLVED_FACTORY_DECORATOR" for c in data["coverage"])
    assert not data["frameworks"]


@pytest.mark.parametrize("decorator", ["lru_cache", "lru_cache()", "lru_cache(maxsize=None, typed=True)", "lru_cache(8, False)"])
def test_literal_lru_cache_factory_forms_remain_supported(tmp_path, decorator):
    source = '''from functools import lru_cache
from langchain.agents import create_agent
@DECORATOR
def agent():
    return create_agent("fake", tools=[])
'''.replace("DECORATOR", decorator)
    data = snapshot(tmp_path, {"agent.py": source})
    assert data["frameworks"] == ["langchain"]


@pytest.mark.parametrize("mutator, tool_expression", [
    ("TOOLS.clear()", "TOOLS"),
    ("global TOOLS\n    TOOLS = []", "TOOLS"),
    ("global save_note\n    save_note = replacement", "[save_note]"),
])
def test_no_argument_factory_helper_mutation_does_not_preserve_affected_literals(tmp_path, mutator, tool_expression):
    source = '''from langchain.agents import create_agent
def save_note(): return "done"
TOOLS = [save_note]
def mutate():
    MUTATION
def agent():
    ignored = mutate()
    return create_agent("fake", tools=TOOL_EXPRESSION)
'''.replace("MUTATION", mutator).replace("TOOL_EXPRESSION", tool_expression)
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "registers_tool") == []
    assert any(c["area"] == "tools" and c["status"] == "unknown" for c in data["coverage"])


def test_factory_conditional_binding_does_not_fall_back_to_global_tools(tmp_path):
    source = '''from langchain.agents import create_agent
def save_note(): return "done"
TOOLS = [save_note]
def agent():
    if flag:
        TOOLS = dynamic()
    return create_agent("fake", tools=TOOLS)
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "registers_tool") == []
    assert any(c["reason"] == "CONDITIONAL_FACTORY_BINDINGS_UNRESOLVED" for c in data["coverage"])


@pytest.mark.parametrize("mutation", ["TOOLS.clear()", "mutate()"])
def test_ancestor_factory_mutation_survives_no_argument_callee_chain(tmp_path, mutation):
    source = '''from langchain.agents import create_agent
def save_note(): return "saved"
TOOLS = [save_note]
def mutate(): TOOLS.clear()
def build():
    return create_agent("fake", tools=TOOLS)
def agent():
    MUTATION
    return build()
'''.replace("MUTATION", mutation)
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "registers_tool") == []
    assert any(c["reason"] == "UNRESOLVED_TOOL_INVENTORY" for c in data["coverage"])


def test_ancestor_helper_cannot_leave_stale_positive_approval_in_callee(tmp_path):
    source = '''from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
def save_note(): return "saved"
POLICY = {"save_note": True}
def mutate_policy(): POLICY.clear()
def build():
    return create_agent("fake", tools=[save_note], middleware=[HumanInTheLoopMiddleware(interrupt_on=POLICY)])
def agent():
    ignored = mutate_policy()
    return build()
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "requires_approval")[0][-1] == "unknown"


def test_conditional_tool_local_cannot_alias_same_named_global_sink(tmp_path):
    source = AGENT.replace("    records.append(application)",
                           "    if flag:\n        records = []\n    records.append(application)")
    data = snapshot(tmp_path, {"agent.py": source, "storage.py": "records = []\n"}, targets=TARGETS)
    assert facts(data, "may_write")[0][-1] == "unknown"


def test_varargs_factory_does_not_resolve_to_global_tool_inventory(tmp_path):
    source = '''from langchain.agents import create_agent
def save_note(): return "saved"
args = [save_note]
def agent(*args):
    return create_agent("fake", tools=args)
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "registers_tool") == []
    assert any(c["reason"] == "UNRESOLVED_TOOL_INVENTORY" for c in data["coverage"])


def test_kwargs_factory_does_not_resolve_to_global_approval_mapping(tmp_path):
    source = '''from deepagents import create_deep_agent
def save_note(): return "saved"
kwargs = {"save_note": True}
def agent(**kwargs):
    return create_deep_agent(model="fake", tools=[save_note], interrupt_on=kwargs)
'''
    data = snapshot(tmp_path, {"agent.py": source})
    assert facts(data, "requires_approval")[0][-1] == "unknown"


@pytest.mark.parametrize("binding", [
    "class CustomPath(Path): pass\nRECORDS = CustomPath('records.json')",
    "class Replacement:\n    def write_text(self, value): pass\nPath = Replacement\nRECORDS = Path()",
])
def test_path_subclass_or_shadow_is_not_concrete_filesystem_effect_evidence(tmp_path, binding):
    source = '''from pathlib import Path
from langchain.agents import create_agent
BINDING
def write_record(value):
    RECORDS.write_text(value)
agent = create_agent("fake", tools=[write_record])
'''.replace("BINDING", binding)
    data = snapshot(tmp_path, {"agent.py": source}, targets={"record": {"symbol": "agent.py:RECORDS"}})
    assert facts(data, "may_write")[0][-1] == "unknown"


def test_imported_end_key_and_compile_state_options_are_preserved(tmp_path):
    source = GRAPH.replace('builder.add_edge("reason", "tools")',
                           'builder.add_conditional_edges("reason", route, {"call": "tools", END: END})')
    source = source.replace("builder.compile()", "builder.compile(checkpointer=saver, store=store)")
    data = snapshot(tmp_path, {"agent.py": source}, entry="agent.py:graph")
    assert any(e["attributes"].get("condition") == "__end__" and e["target"] == "tracker:main:__end__" for e in data["edges"])
    graph = next(n for n in data["nodes"] if n["id"] == "tracker:main")
    assert graph["attributes"]["checkpointer_supplied"] is True
    assert graph["attributes"]["store_supplied"] is True
    assert {c["reason"] for c in data["coverage"]} >= {
        "CHECKPOINTER_RETENTION_NOT_VERIFIED", "STORE_RETENTION_NOT_VERIFIED"}
    assert not any("C_p" in formula for formula in project_formula(data).values())


@pytest.mark.parametrize("arguments", ["**options", "saver"])
def test_dynamic_or_positional_graph_compile_options_are_unknown(tmp_path, arguments):
    source = GRAPH.replace("builder.compile()", f"builder.compile({arguments})")
    data = snapshot(tmp_path, {"agent.py": source}, entry="agent.py:graph")
    assert any(c["reason"] == "GRAPH_COMPILE_OPTIONS_UNRESOLVED" for c in data["coverage"])


def test_bind_tools_advertisement_does_not_create_execution_or_approval_facts(tmp_path):
    source = GRAPH.replace('builder.add_node("tools", ToolNode([read_note]))',
                           'model = unknown_model.bind_tools([read_note])\nbuilder.add_node("tools", reason)')
    data = snapshot(tmp_path, {"agent.py": source}, entry="agent.py:graph")
    assert facts(data, "registers_tool") == []
    assert facts(data, "requires_approval") == []
    assert facts(data, "may_write") == []
