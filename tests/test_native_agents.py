"""Native-agent recognition oracles, independent of graph class naming."""

import hashlib
import json

import pytest

from asm.agents import analyze_agents


SOURCE = '''from typing import TypedDict
from pathlib import Path
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.messages import ToolMessage
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolNode
from langgraph.types import Command

class State(TypedDict):
    messages: list

@tool
def inspect_file() -> str:
    return Path("record.txt").read_text()

tools = [inspect_file]
model = ChatOpenAI(model="fake").bind_tools(tools)

def reason(state: State):
    response = model.invoke(state["messages"])
    return Command(goto="tools", update={"messages": [response]})

workflow = StateGraph(State)
workflow.add_node("reason", reason)
workflow.add_node("tools", ToolNode(tools))
workflow.add_edge(START, "reason")
workflow.add_edge("tools", "reason")
agent = workflow.compile()
'''


def report(tmp_path, source=SOURCE, *, filename="agent.py", select=None):
    path = tmp_path / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source)
    return analyze_agents(path, root=tmp_path, select=select)


def native(result):
    return [definition for definition in result.definitions
            if definition.constructor in {"langgraph.graph.StateGraph", "langgraph.graph.state.StateGraph"}]


def composite(definition):
    return definition.identity[definition.id]


def test_native_core_requires_model_state_and_feedback_witnesses(tmp_path):
    result = report(tmp_path)
    definitions = native(result)
    assert len(definitions) == 1
    definition = definitions[0]
    value = composite(definition)
    assert {"E_s", "G_c", "W_m", "R_t", "F_s"} <= {element.symbol for element in value.formula.elements()}
    assert definition.framework == "langgraph"
    assert definition.identity.kind == "declared"
    assert definition.runtime_reachability == "not_assessed"
    assert not definition.complete
    detail = value.metadata["native_graph"]
    assert detail["message_state_field"] == "messages"
    assert detail["model_node"] == "reason"
    assert detail["handler_nodes"] == ["tools"]
    assert detail["tool_dispatch"] == "resolved_literal_inventory"
    assert {row["basis"] for row in detail["routes"]} == {"literal_edge", "returned_command"}
    assert {row["name"] for row in value.metadata["tool_references"]} == {"inspect_file"}
    assert {row["status"] for row in value.metadata["tool_references"]} == {"resolved"}
    evidence = {row["id"]: row for row in definition.evidence}
    for key in ("constructor_evidence_ids", "compile_evidence_ids", "model_evidence_ids", "state_update_evidence_ids"):
        assert detail[key] and set(detail[key]) <= evidence.keys()
    for row in definition.evidence:
        assert row["sha256"] == hashlib.sha256(SOURCE.encode()).hexdigest()
    assert {row["reason"] for row in definition.coverage} >= {
        "NATIVE_HANDLER_APPROVAL_NOT_PROVEN", "NATIVE_RUNTIME_ROUTE_REACHABILITY_NOT_ASSESSED"}
    json.dumps(result.to_dict())


def test_import_and_binding_aliases_and_source_move_preserve_formula(tmp_path):
    before = native(report(tmp_path))[0]
    renamed = SOURCE.replace("from langgraph.graph import StateGraph,", "from langgraph.graph import StateGraph as Graph,")
    renamed = renamed.replace("StateGraph(State)", "Graph(State)")
    renamed = renamed.replace("workflow", "assembly").replace("reason", "decide").replace("inspect_file", "inspect_artifact")
    renamed = renamed.replace('response = model.invoke(state["messages"])', 'context = state\n    response = model.invoke(context.get("messages", []))')
    after = native(report(tmp_path, renamed, filename="moved/renamed.py"))[0]
    assert before.id != after.id
    assert composite(before).notation() == composite(after).notation()


@pytest.mark.parametrize("change", [
    lambda text: text.replace('.bind_tools(tools)', ''),
    lambda text: text.replace('workflow.add_edge("tools", "reason")', 'workflow.add_edge("tools", END)'),
    lambda text: text.replace('workflow.add_edge(START, "reason")', 'workflow.add_edge(START, END)'),
    lambda text: text.replace('update={"messages": [response]}', 'update={"messages": []}'),
    lambda text: text.replace('update={"messages": [response]}', 'update={"other": [response]}'),
    lambda text: text.replace('ChatOpenAI(model="fake")', 'unverified_model()'),
    lambda text: text.replace('from langchain_openai import ChatOpenAI', 'from unrelated import ChatOpenAI'),
    lambda text: text.replace('from langgraph.graph import StateGraph, START, END', 'from unrelated import StateGraph, START, END'),
    lambda text: text.replace('from langgraph.prebuilt import ToolNode', 'from unrelated import ToolNode'),
    lambda text: text.replace('tools = [inspect_file]', 'tools = []'),
])
def test_workflows_utility_calls_and_unverified_contracts_abstain(tmp_path, change):
    assert native(report(tmp_path, change(SOURCE))) == []


def test_unreturned_command_does_not_establish_a_route(tmp_path):
    source = SOURCE.replace('return Command(goto="tools", update={"messages": [response]})',
        'unused = Command(goto="tools")\n    return {"messages": [response]}')
    assert native(report(tmp_path, source)) == []


@pytest.mark.parametrize("body", [
    'if False:\n        response = model.invoke(state["messages"])\n        return Command(goto="tools", update={"messages": [response]})\n    return {}',
    'if True:\n        return {}\n    response = model.invoke(state["messages"])\n    return Command(goto="tools", update={"messages": [response]})',
    'return {}\n    response = model.invoke(state["messages"])\n    return Command(goto="tools", update={"messages": [response]})',
])
def test_statically_dead_model_paths_do_not_create_agents(tmp_path, body):
    source = SOURCE.replace('response = model.invoke(state["messages"])\n    return Command(goto="tools", update={"messages": [response]})', body)
    assert native(report(tmp_path, source)) == []


@pytest.mark.parametrize("mutation", [
    'model.invoke = replacement',
    'ChatOpenAI.invoke = replacement',
    'workflow.compile = replacement',
    'mutate_graph(workflow)',
    'patch_model(model)',
    'workflow.nodes["reason"] = replacement',
    'reason.__code__ = replacement',
])
def test_visible_model_and_graph_mutation_invalidates_contract(tmp_path, mutation):
    source = SOURCE.replace('agent = workflow.compile()', mutation + '\nagent = workflow.compile()')
    assert native(report(tmp_path, source)) == []


def test_model_binding_parameter_and_late_reassignment_remain_unknown(tmp_path):
    source = SOURCE.replace('def reason(state: State):', 'def reason(state: State, model):')
    assert native(report(tmp_path, source)) == []
    source = SOURCE.replace('workflow = StateGraph(State)', 'model = unknown_model\nworkflow = StateGraph(State)')
    assert native(report(tmp_path, source)) == []


def test_mismatched_model_and_executor_inventories_do_not_claim_ownership(tmp_path):
    source = SOURCE.replace('ToolNode(tools)', 'ToolNode([])')
    definition = native(report(tmp_path, source))[0]
    assert composite(definition).metadata["tools"] == []
    assert composite(definition).metadata["native_graph"]["tool_dispatch"] == "unresolved"
    assert "NATIVE_MODEL_EXECUTOR_TOOL_MISMATCH" in {row["reason"] for row in definition.coverage}


def test_mutated_tool_inventory_keeps_core_but_abstains_on_effects(tmp_path):
    source = SOURCE.replace('agent = workflow.compile()', 'tools.append(unknown_tool)\nagent = workflow.compile()')
    definition = native(report(tmp_path, source))[0]
    assert composite(definition).metadata["tools"] == []
    assert not definition.complete


def test_literal_custom_dispatcher_preserves_agent_tool_ownership(tmp_path):
    source = SOURCE.replace('def reason(state: State):', '''TOOL_MAP = {item.name: item for item in tools}

def execute(state):
    last = state["messages"][-1]
    results = []
    for call in last.tool_calls:
        name = call["name"]
        selected = TOOL_MAP[name]
        result = selected.invoke(call["args"])
        results.append(ToolMessage(content=result, tool_call_id=call["id"]))
    return {"messages": results}

def reason(state: State):''')
    source = source.replace('ToolNode(tools)', 'execute')
    definition = native(report(tmp_path, source))[0]
    value = composite(definition)
    assert value.metadata["native_graph"]["tool_dispatch"] == "resolved_literal_inventory"
    assert value.metadata["tools"] == ["inspect_file"]
    assert value.metadata["native_graph"]["tool_dispatch_evidence_ids"]


def test_custom_handler_name_lookup_must_come_from_model_message(tmp_path):
    source = SOURCE.replace('def reason(state: State):', '''TOOL_MAP = {item.name: item for item in tools}

def execute(state):
    last = state["messages"][-1]
    results = []
    for call in last.tool_calls:
        selected = TOOL_MAP["inspect_file"]
        result = selected.invoke({})
        results.append(ToolMessage(content=result, tool_call_id=call["id"]))
    return {"messages": results}

def reason(state: State):''')
    source = source.replace('ToolNode(tools)', 'execute')
    definition = native(report(tmp_path, source))[0]
    assert composite(definition).metadata["native_graph"]["tool_dispatch"] == "unresolved"
    assert composite(definition).metadata["tools"] == []


def test_multiple_cognitive_owners_in_one_feedback_component_abstain(tmp_path):
    source = SOURCE.replace('workflow.add_node("tools", ToolNode(tools))',
        'workflow.add_node("tools", ToolNode(tools))\nworkflow.add_node("second", reason)')
    source = source.replace('workflow.add_edge("tools", "reason")',
        'workflow.add_edge("tools", "reason")\nworkflow.add_edge("tools", "second")\nworkflow.add_edge("second", "reason")')
    assert native(report(tmp_path, source)) == []


def test_native_selection_by_returned_definition_id(tmp_path):
    first = native(report(tmp_path))[0]
    selected = report(tmp_path, select=first.id)
    assert [definition.id for definition in native(selected)] == [first.id]


def test_native_stategraph_and_standard_constructor_definitions_coexist(tmp_path):
    source = SOURCE + '\nfrom langchain.agents import create_agent\nstandard = create_agent("fake", tools=[])\n'
    result = report(tmp_path, source)
    assert len(native(result)) == 1
    assert len(result.definitions) == 2


def test_factory_graph_and_bound_configuration_preserve_source_conditions(tmp_path):
    prefix, body = SOURCE.split('model = ChatOpenAI', 1)
    source = prefix + 'def factory(config):\n    if config["enabled"]:\n' + '\n'.join(
        '        ' + line for line in ('model = ChatOpenAI' + body).splitlines())
    path = tmp_path / "agent.py"
    path.write_text(source)
    enabled = analyze_agents(path, root=tmp_path, select="factory", bindings={"config": {"enabled": True}})
    disabled = analyze_agents(path, root=tmp_path, select="factory", bindings={"config": {"enabled": False}})
    assert len(native(enabled)) == 1
    assert not native(disabled)
    definition = native(enabled)[0]
    assert definition.conditional
    assert definition.configuration["status"] == "supplied"
    assert definition.configuration["parameters"] == {"config": {"enabled": True}}


def test_graph_breakpoint_is_reported_without_inventing_tool_gate(tmp_path):
    source = SOURCE.replace('workflow.compile()', 'workflow.compile(interrupt_before=["tools"])')
    definition = native(report(tmp_path, source))[0]
    value = composite(definition)
    assert "[gated]" not in value.notation()
    assert value.metadata["native_graph"]["approval_candidates"]
    assert "NATIVE_GRAPH_INTERRUPT_NOT_TOOL_APPROVAL_PROOF" in {row["reason"] for row in definition.coverage}


def test_unused_conditional_path_map_cannot_invent_tool_feedback(tmp_path):
    source = SOURCE.replace('return Command(goto="tools", update={"messages": [response]})',
                            'return {"messages": [response]}')
    source = source.replace('workflow = StateGraph(State)', 'def route(state):\n    return END\n\nworkflow = StateGraph(State)')
    source = source.replace('workflow.add_edge(START, "reason")',
        'workflow.add_edge(START, "reason")\nworkflow.add_conditional_edges("reason", route, {"tools": "tools", END: END})')
    assert not native(report(tmp_path, source))
