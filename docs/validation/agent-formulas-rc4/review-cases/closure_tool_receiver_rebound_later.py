from pathlib import Path
from langchain.agents import create_agent
from langchain_core.tools import tool
class Fake:
    def write_text(self, value): return None
def make():
    root = Path("notes")
    @tool
    def save_note(value: str):
        root.write_text(value)
    root = Fake()
    return create_agent("fake", tools=[save_note])
