"""Entry point: a create_agent call whose tools all live in src/."""

from starter_runtime import StarterMiddleware
from langchain.agents import create_agent

from src.query import query_data
from src.todos import AgentState, todo_tools
from src.form import generate_form

agent = create_agent(
    model="example-model",
    tools=[query_data, *todo_tools, generate_form],
    middleware=[StarterMiddleware()],
    state_schema=AgentState,
    system_prompt="Answer briefly.",
)

graph = agent
