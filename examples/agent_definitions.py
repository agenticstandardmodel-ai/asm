"""Source fixture for ``asm agents``; ASM reads it without importing it.

The framework, model and runtime tools need not be installed or supplied to
derive the supported part of these definitions. Do not execute this file as a
demo application.
"""

from pathlib import Path

from deepagents import create_deep_agent
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool


REPORT = Path("report.txt")


@tool
def save_report(content: str) -> str:
    """Save the report."""
    REPORT.write_text(content, encoding="utf-8")
    return "saved"


def build_writer(model, runtime_tools):
    return create_agent(
        model=model,
        tools=[save_report, *runtime_tools],
        middleware=[HumanInTheLoopMiddleware(interrupt_on={"save_report": True})],
    )


def build_research_team(model, search_tool):
    researcher = {"name": "researcher", "tools": [search_tool]}
    return create_deep_agent(
        model=model,
        tools=[],
        subagents=[researcher],
    )
