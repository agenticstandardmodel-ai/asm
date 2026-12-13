from langchain.agents import create_agent
def make():
    return create_agent("fake", tools=[])
def replacement(*args, **kwargs): return None
create_agent = replacement
