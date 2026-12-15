from pathlib import Path
from langchain.agents import create_agent
from langchain_core.tools import tool
ROOT = Path("notes")
@tool
def save_note(value: str):
    ROOT.write_text(value)
class Fake:
    def write_text(self, value): return None
ROOT = Fake()
agent = create_agent("fake", tools=[save_note])
