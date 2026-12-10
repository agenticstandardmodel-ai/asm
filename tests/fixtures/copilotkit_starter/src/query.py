from langchain.tools import tool


@tool
def query_data(query: str):
    """Query the sample dataset for rows to chart."""
    return sample_db.query(query)
