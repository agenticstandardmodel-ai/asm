# Tools whose names understate what they do: each mutates state, but each
# also carries a read-ish token (or no recognized verb at all). Before the
# classifier resolved evidence across tiers, all three extracted as read
# couplings — the exact understatement `asm` exists to catch.

from langchain.tools import tool
from langgraph.prebuilt import create_react_agent


@tool
def update_search_index(doc_id: str) -> str:
    """Rewrite the indexed copy of a document."""
    return index_db.update(doc_id)


@tool
def delete_cached_query(key: str) -> str:
    """Permanently remove a cached query result."""
    return cache_db.delete(key)


@tool
def frobnicate_widget(widget_id: str) -> str:
    """Do something proprietary to a widget."""
    return widget_api.frobnicate(widget_id)


agent = create_react_agent(
    model="anthropic:claude-sonnet-4-6",
    tools=[update_search_index, delete_cached_query, frobnicate_widget],
)
