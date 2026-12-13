from langchain_core.tools import tool
from storage import records


@tool("track_application")
def record_application(company: str) -> str:
    """Write one application record to the configured application sink."""
    records.append({"company": company})
    return "Recorded"
