"""Source-only quickstart. ASM does not import this module or call the model."""
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from tools import record_application

agent = create_agent(
    model="deployment-configured-model",
    tools=[record_application],
    middleware=[HumanInTheLoopMiddleware(interrupt_on={"track_application": True})],
)
