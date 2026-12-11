from langchain.agents import AgentState as BaseAgentState
from langchain.tools import tool


class AgentState(BaseAgentState):
    todos: list


@tool
def manage_todos(todos: list):
    """Replace the current todo list in agent state."""
    return {"todos": todos}


@tool
def get_todos():
    """Return the current todo list from agent state."""
    return []


todo_tools = [
    manage_todos,
    get_todos,
]
