from langchain.agents import create_agent
from langchain_core.tools import tool
from registry import load_tools


@tool
def search_docs(query: str):
    """Search help documents."""
    return help_api.search(query)


agent = create_agent(model="example-model", tools=[search_docs, *load_tools("notes")])
