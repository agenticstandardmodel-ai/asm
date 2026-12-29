"""Replay only the two bundled examples with scripted models and a temporary booking."""

from contextlib import chdir
from pathlib import Path
from runpy import run_path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from deepagents import create_deep_agent
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langsmith import tracing_context


class ScriptedModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):
        return self


def scripted(name, **args):
    call = {"name": name, "args": args, "id": "call_" + name}
    return ScriptedModel(responses=[
        AIMessage(content="", tool_calls=[call]),
        AIMessage(content="Done"),
    ])


def probe(version, delegated):
    source = Path(__file__).resolve().parent / version / "agent.py"
    request = "Move my booking to Friday."

    def build(**kwargs):
        # Keep the real agent and tool configuration. Script only route selection
        # and the requested tool calls, so the model cannot decide the outcome.
        kwargs["model"] = (
            scripted("task", description=request, subagent_type="reservations")
            if delegated else scripted("update_booking", day="Friday")
        )
        kwargs["subagents"][0]["model"] = scripted("update_booking", day="Friday")
        return create_deep_agent(**kwargs)

    with TemporaryDirectory() as folder, chdir(folder), tracing_context(enabled=False):
        booking = Path("booking.txt")
        booking.write_text("Monday")
        with patch("deepagents.create_deep_agent", build):
            agent = run_path(str(source))["agent"]
        result = agent.invoke({"messages": [("user", request)]}, {"configurable": {"thread_id": "test"}})
        pending = [
            action["name"]
            for stop in result.get("__interrupt__", [])
            for action in stop.value["action_requests"]
        ]
        day = booking.read_text()
        route = "delegated" if delegated else "direct"
        print(f"{version:6} {route:9} pending approval = {', '.join(pending) or 'none'}, booking = {day}")
        should_pause = not (delegated and version == "after")
        expected = (["update_booking"], "Monday") if should_pause else ([], "Friday")
        if (pending, day) != expected:
            raise AssertionError(f"Unexpected outcome for {version} {route}")


if __name__ == "__main__":
    for version in ["before", "after"]:
        for delegated in [False, True]:
            probe(version, delegated)
