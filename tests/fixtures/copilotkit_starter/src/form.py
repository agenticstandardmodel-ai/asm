from langchain.tools import tool


@tool
def generate_form() -> str:
    """Render a form in the chat interface."""
    return "form"
