"""A minimal agent demonstrating LangChain 1.x's native human-approval
gate. Mirrors tests/fixtures/gated_middleware_agent.py -- pinned by
tests/test_middleware_gating.py, not just shown here.
"""

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool


@tool
def send_wire_transfer(account: str, amount: float) -> str:
    """Send a wire transfer to an external account."""
    return wire_api.send(account, amount)


@tool
def read_balance(account: str) -> str:
    """Read an account balance. Auto-approved, no gate needed."""
    return accounts_db.read(account)


agent = create_agent(
    model="anthropic:claude-sonnet-5",
    tools=[send_wire_transfer, read_balance],
    middleware=[
        HumanInTheLoopMiddleware(interrupt_on={
            "send_wire_transfer": True,   # requires human approval
            "read_balance": False,        # explicitly exempted
        }),
    ],
)
