from langchain_core.tools import tool
from storage import records


@tool("track_application")
def track_application(record: dict) -> str:
    """Write one application record to the configured collection."""
    records.append(record)
    return "Application recorded"
