# A minimal Deep Agents construction with no sandbox backend and no
# sub-agents — exercises the uncontained file-system-coupling path and the
# case where the harness middleware still supplies workflow state.

from deepagents import create_deep_agent
from langchain.tools import tool


@tool
def get_weather(city: str) -> str:
    """Look up the current weather for a city."""
    return weather_api.get(city)


agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-6",
    tools=[get_weather],
)
