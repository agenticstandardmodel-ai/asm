"""Local LangChain fixture. Run only through the network-disabled test harness."""

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langgraph.checkpoint.memory import InMemorySaver
from scripted_model import ScriptedModel
from tools import track_application

agent = create_agent(
    model=ScriptedModel(),
    tools=[track_application],
    middleware=[HumanInTheLoopMiddleware(interrupt_on={"track_application": True})],
    checkpointer=InMemorySaver(),
)
