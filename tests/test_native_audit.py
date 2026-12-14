"""Independent native-contract regressions found during milestone review."""

import pytest

from pathlib import Path
import runpy

_fixtures = runpy.run_path(str(Path(__file__).with_name("test_native_agents.py")))
SOURCE, composite, native, report = (_fixtures[name] for name in ("SOURCE", "composite", "native", "report"))


CUSTOM = SOURCE.replace('def reason(state: State):', '''TOOL_MAP = {item.name: item for item in tools}

def execute(state):
    last = state["messages"][-1]
    results = []
    for call in last.tool_calls:
        name = call["name"]
        selected = TOOL_MAP[name]
        result = selected.invoke(call["args"])
        results.append(ToolMessage(content=result, tool_call_id=call["id"]))
    return {"messages": results}

def reason(state: State):''').replace('ToolNode(tools)', 'execute')


def test_toolnode_default_message_channel_cannot_prove_a_history_roundtrip(tmp_path):
    mismatched = SOURCE.replace("messages", "history")
    assert not native(report(tmp_path, mismatched))
    explicit = mismatched.replace("ToolNode(tools)", 'ToolNode(tools, messages_key="history")')
    assert len(native(report(tmp_path, explicit))) == 1


@pytest.mark.parametrize("update", [
    '{"messages": [response], "messages": []}',
    '{"messages": [response] if False else []}',
])
def test_discarded_model_response_cannot_establish_a_state_roundtrip(tmp_path, update):
    source = SOURCE.replace('update={"messages": [response]}', 'update=' + update)
    assert not native(report(tmp_path, source))


@pytest.mark.parametrize("update", [
    '{"messages": [], "messages": [response]}',
    '{"messages": [response] if True else []}',
])
def test_effective_model_response_is_retained_after_dict_and_branch_resolution(tmp_path, update):
    source = SOURCE.replace('update={"messages": [response]}', 'update=' + update)
    assert len(native(report(tmp_path, source))) == 1


@pytest.mark.parametrize("source,mutation", [
    (CUSTOM, 'TOOL_MAP["inspect_file"] = replacement'),
    (SOURCE, 'inspect_file.invoke = replacement'),
])
def test_mutated_dispatch_or_callable_invalidates_executable_tool_ownership(tmp_path, source, mutation):
    source = source.replace('agent = workflow.compile()', mutation + '\nagent = workflow.compile()')
    definitions = native(report(tmp_path, source))
    assert len(definitions) == 1
    value = composite(definitions[0])
    assert value.metadata["tools"] == []
    assert value.metadata["native_graph"]["tool_dispatch"] == "unresolved"
    assert "R_t+F_s" not in value.notation()
    assert "NATIVE_EXECUTABLE_TOOL_INVENTORY_UNRESOLVED" in {row["reason"] for row in definitions[0].coverage}


def test_same_line_edge_before_compile_preserves_native_feedback(tmp_path):
    source = SOURCE.replace('workflow.add_edge("tools", "reason")\nagent = workflow.compile()',
                            'workflow.add_edge("tools", "reason"); agent = workflow.compile()')
    assert len(native(report(tmp_path, source))) == 1


def test_same_line_edge_after_compile_does_not_create_feedback(tmp_path):
    source = SOURCE.replace('workflow.add_edge("tools", "reason")\nagent = workflow.compile()',
                            'agent = workflow.compile(); workflow.add_edge("tools", "reason")')
    assert not native(report(tmp_path, source))
