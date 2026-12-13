"""Optional installed-framework protocol pilot; no hosted model or network.

Install tests/framework-pilot-requirements.txt into a separate environment,
then run this file directly. This is deliberately outside normal pytest
discovery so ASM's dependency-light static suite stays dependency-light.
"""

import argparse
import importlib.metadata
import json
import os
import socket
import tempfile
from pathlib import Path
from typing import Literal, TypedDict

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command, interrupt
from deepagents import create_deep_agent

EXPECTED_VERSIONS = {
    "langchain": "1.6.0",
    "langgraph": "1.3.3",
    "deepagents": "0.7.49",
    "langchain-core": "1.9.4",
    "langgraph-checkpoint": "4.3.2",
}


def deny_network(*args, **kwargs):
    raise AssertionError("This local pilot must not use the network")


socket.socket.connect = deny_network
socket.create_connection = deny_network


class ScriptedModel(BaseChatModel):
    @property
    def _llm_type(self):
        return "asm-local-scripted-model"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if any(isinstance(message, ToolMessage) for message in messages):
            message = AIMessage(content="Scenario completed")
        else:
            message = AIMessage(content="", tool_calls=[{
                "name": "record_application", "args": {"record": "test-record"},
                "id": "application-call-1", "type": "tool_call"
            }])
        return ChatResult(generations=[ChatGeneration(message=message)])


def run_tool_agent(framework, decision, no_write=False):
    with tempfile.TemporaryDirectory(prefix="asm-framework-") as directory:
        sink = Path(directory) / "application_record.json"
        sink.write_text("[]", encoding="utf-8")

        @tool
        def record_application(record: str) -> str:
            """Write one application record into this scenario's temporary sink."""
            if not no_write:
                sink.write_text(json.dumps([record]), encoding="utf-8")
            return "Recorded"

        model = ScriptedModel()
        if framework == "langchain":
            app = create_agent(
                model=model,
                tools=[record_application],
                middleware=[HumanInTheLoopMiddleware(
                    interrupt_on={"record_application": {"allowed_decisions": ["approve", "reject"]}}
                )],
                checkpointer=InMemorySaver(),
            )
        else:
            app = create_deep_agent(
                model=model,
                tools=[record_application],
                interrupt_on={"record_application": {"allowed_decisions": ["approve", "reject"]}},
                checkpointer=InMemorySaver(),
            )
        config = {"configurable": {"thread_id": f"{framework}-{decision}-{no_write}"}}
        result = app.invoke({"messages": [HumanMessage(content="Record this application")]}, config)
        assert json.loads(sink.read_text()) == [], "Record existed before decision"
        pending = result["__interrupt__"]
        assert len(pending) == 1
        request = pending[0].value
        assert request["action_requests"][0]["name"] == "record_application"
        assert request["action_requests"][0]["args"] == {"record": "test-record"}
        assert request["review_configs"][0]["action_name"] == "record_application"
        assert request["review_configs"][0]["allowed_decisions"] == ["approve", "reject"]
        resumed = app.invoke(Command(resume={"decisions": [{"type": decision}]}), config)
        assert not resumed.get("__interrupt__"), "The matching decision did not resume the request"
        assert any(
            isinstance(message, ToolMessage) and message.tool_call_id == "application-call-1"
            for message in resumed["messages"]
        ), "No tool response was correlated with the reviewed action"
        observed = json.loads(sink.read_text())
        expected = ["test-record"] if decision == "approve" and not no_write else []
        assert observed == expected, (framework, decision, observed)
        return {
            "framework": framework, "decision": decision, "no_write_control": no_write,
            "host_presented_matching_action": True,
            "host_returned_matching_decision": True,
            "record_before_decision": False,
            "record_after_decision": bool(observed),
            "independent_sink_read": True,
        }


def run_native_graph(decision):
    class State(TypedDict):
        record: str

    with tempfile.TemporaryDirectory(prefix="asm-framework-") as directory:
        sink = Path(directory) / "application_record.json"
        sink.write_text("[]", encoding="utf-8")

        def approval(state: State) -> Command[Literal["write", "__end__"]]:
            response = interrupt({"action": "record_application", "record": state["record"]})
            return Command(goto="write" if response == "approve" else END)

        def write(state: State):
            sink.write_text(json.dumps([state["record"]]), encoding="utf-8")
            return {}

        builder = StateGraph(State)
        builder.add_node("approval", approval)
        builder.add_node("write", write)
        builder.add_edge(START, "approval")
        builder.add_edge("write", END)
        app = builder.compile(checkpointer=InMemorySaver())
        config = {"configurable": {"thread_id": f"langgraph-{decision}"}}
        result = app.invoke({"record": "test-record"}, config)
        assert json.loads(sink.read_text()) == []
        assert result["__interrupt__"][0].value == {"action": "record_application", "record": "test-record"}
        resumed = app.invoke(Command(resume=decision), config)
        assert not resumed.get("__interrupt__"), "The matching decision did not resume the request"
        observed = json.loads(sink.read_text())
        assert observed == (["test-record"] if decision == "approve" else [])
        return {
            "framework": "langgraph", "decision": decision,
            "host_presented_matching_action": True,
            "host_returned_matching_decision": True,
            "record_before_decision": False,
            "record_after_decision": bool(observed),
            "independent_sink_read": True,
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Optional JSON result path")
    args = parser.parse_args()
    versions = {
        package: importlib.metadata.version(package)
        for package in EXPECTED_VERSIONS
    }
    if versions != EXPECTED_VERSIONS:
        raise SystemExit(
            "Framework versions differ from this pilot's tested envelope. "
            "Install tests/framework-pilot-requirements.txt. "
            f"Observed: {versions!r}"
        )
    results = [run_tool_agent(framework, decision)
               for framework in ["langchain", "deepagents"]
               for decision in ["approve", "reject"]]
    results += [run_tool_agent(framework, "approve", no_write=True)
                for framework in ["langchain", "deepagents"]]
    results += [run_native_graph(decision) for decision in ["approve", "reject"]]
    report = {
        "scope": "framework_protocol_pilot",
        "versions": versions,
        "network_disabled": True,
        "scenario_count": len(results),
        "results": results,
    }
    rendered = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
