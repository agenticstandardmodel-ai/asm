from typing import TypedDict, Literal
from langgraph.graph import StateGraph, START, END
from langgraph.types import Command
class State(TypedDict):
    value: int
def a(state: State) -> Command[Literal["b"]]:
    return Command(goto="b")
def b(state: State):
    return {}
builder = StateGraph(State)
builder.add_node("a", a)
builder.add_node("b", b)
builder.add_edge(START, "a")
builder.add_edge("b", END)
graph = builder.compile()
