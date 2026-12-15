from langchain.agents import create_agent
from deepagents import create_deep_agent
worker = create_agent("fake", tools=[])
parent = create_deep_agent("fake", tools=[], subagents=[{
    "name": "worker", "description": "Worker", "runnable": worker,
}])
