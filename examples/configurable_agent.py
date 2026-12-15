"""Source-only configuration example; ASM never imports this module."""

from pathlib import Path

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool


NOTES = Path("notes.txt")


@tool
def read_note() -> str:
    """Read the current note."""
    return NOTES.read_text()


@tool
def revise_note(value: str) -> str:
    """Read the previous note when present, then store the revision."""
    previous = NOTES.read_text() if NOTES.exists() else ""
    NOTES.write_text(value)
    return previous


def build_agent(config):
    if config["write"]:
        tools = [read_note, revise_note]
    else:
        tools = [read_note]
    middleware = [HumanInTheLoopMiddleware(interrupt_on={"revise_note": True})] if config.get("approval", False) else []
    return create_agent("example:model", tools=tools, middleware=middleware)
