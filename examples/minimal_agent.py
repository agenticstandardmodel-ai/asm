"""Source fixture for ASM analysis; do not execute this agent definition.

Analyze with: asm extract examples/minimal_agent.py
ASM reads the source without importing LangChain or calling a model.
"""

from langchain.agents import create_agent
from langchain_core.tools import tool


@tool
def search_docs(query: str) -> str:
    """Search the help center."""
    return help_center_api.search(query)  # deployment client, intentionally omitted


agent = create_agent(model="example-model", tools=[search_docs])
