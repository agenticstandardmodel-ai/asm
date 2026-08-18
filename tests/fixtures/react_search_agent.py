# A plain LangChain ReAct-style agent with no special harness — exercises
# the generic LangChainToolAgentAdapter fallback (Section 5.1/5.2 patterns).

from langchain.tools import tool
from langgraph.prebuilt import create_react_agent


@tool
def search_docs(query: str) -> str:
    """Search the public help center for relevant articles."""
    return help_center_api.search(query)


@tool
def update_account(account_id: str, field: str, value: str) -> str:
    """Update a field on the customer's account record."""
    return accounts_db.update(account_id, field, value)


agent = create_react_agent(
    model="anthropic:claude-sonnet-4-6",
    tools=[search_docs, update_account],
)
