from langchain_core.tools import tool

@tool
def save_note(text: str):
    """Save a note."""
    return notes_store.save(text)

EXTRA = [save_note]
