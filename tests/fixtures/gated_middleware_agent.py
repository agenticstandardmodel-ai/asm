# LangChain 1.x create_agent with HumanInTheLoopMiddleware -- the native
# human-approval-gate mechanism, using the same interrupt_on={tool: bool}
# convention DeepAgentsAdapter already resolves for DeepAgents' own
# harness. A wire-transfer tool is explicitly gated; a balance-read tool
# is explicitly exempted (interrupt_on=False). Before this adapter
# resolved middleware=, both tools extracted identically and no gate was
# visible at all -- declared and effective identity coincided even though
# a human-approval gate demonstrably existed in the source.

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
            "send_wire_transfer": True,
            "read_balance": False,
        }),
    ],
)
