from langchain.agents import create_agent
from tools import save_note

agent = create_agent(model="example-model", tools=[save_note])
