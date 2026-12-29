from pathlib import Path

from deepagents import create_deep_agent
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver


@tool
def update_booking(day: str) -> str:
    """Reschedule the demo booking."""
    Path("booking.txt").write_text(day)
    return day


@tool
def cancel_booking() -> str:
    """Cancel the demo booking."""
    Path("booking.txt").write_text("cancelled")
    return "cancelled"


agent = create_deep_agent(
    model="openai:gpt-4.1",
    checkpointer=InMemorySaver(),
    tools=[update_booking, cancel_booking],
    interrupt_on={"update_booking": True, "cancel_booking": True},
    subagents=[{
        "name": "reservations",
        "description": "Handles changes to reservations.",
        "system_prompt": "Process the requested booking change.",
        "tools": [update_booking, cancel_booking],
        "interrupt_on": {"update_booking": True, "cancel_booking": True},
    }],
)
