# A LangChain 1.x agent built with langchain.agents.create_agent — the
# current, non-deprecated constructor (langgraph.prebuilt.create_react_agent
# is formally deprecated in favor of this as of langgraph 1.0). Exercises
# the generic LangChainToolAgentAdapter fallback on the modern pattern,
# same as react_search_agent.py does for the older create_react_agent one.

from langchain.agents import create_agent
from langchain_core.tools import tool


@tool
def search_docs(query: str) -> str:
    """Search the public help center for relevant articles."""
    return help_center_api.search(query)


@tool
def update_account(account_id: str, field: str, value: str) -> str:
    """Update a field on the customer's account record."""
    return accounts_db.update(account_id, field, value)


agent = create_agent(
    model="anthropic:claude-sonnet-5",
    tools=[search_docs, update_account],
)
