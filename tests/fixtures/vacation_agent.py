# Vacation-planning agent implementation, reproduced verbatim from the
# Supplementary Material (Section S1, app:vacation-code) of:
#
#   Andrew Hinton, PhD. "A Periodic Table for Agentic Systems: Structural
#   Identity as a Foundation for Functional Prediction." August 2026.
#
# Used here as a fixture: asm's DeepAgentsAdapter should derive the same
# structural identity the paper derives by hand in Section 6 (Figure 12).

from deepagents import create_deep_agent
from deepagents.backends import LangSmithSandbox
from langchain.tools import tool
from langsmith.sandbox import SandboxClient
from langgraph.checkpoint.memory import MemorySaver

# flight_api, hotel_api and itinerary_db are the deployment's own
# service clients; their definitions are omitted here.

sandbox_client = SandboxClient()
ls_sandbox = sandbox_client.create_sandbox()
sandbox_backend = LangSmithSandbox(sandbox=ls_sandbox)


@tool
def search_flights(origin: str, destination: str, date: str) -> str:
    """Search available flights between two cities on a given date."""
    return flight_api.search(origin, destination, date)


@tool
def book_flight(flight_id: str, passenger_name: str) -> str:
    """Book a specific flight for a named passenger."""
    return flight_api.book(flight_id, passenger_name)


flights_agent = {
    "name": "flights-agent",
    "description": "Searches for, compares, and books flights.",
    "system_prompt": "You are a flight booking specialist. Use the "
                      "execute tool to compare options by total cost "
                      "rather than estimating by hand.",
    "tools": [search_flights, book_flight],
}


@tool
def search_hotels(city: str, check_in: str, check_out: str) -> str:
    """Search available hotels in a city for a date range."""
    return hotel_api.search(city, check_in, check_out)


@tool
def book_hotel(hotel_id: str, guest_name: str,
               check_in: str, check_out: str) -> str:
    """Book a specific hotel room for a named guest."""
    return hotel_api.book(hotel_id, guest_name, check_in, check_out)


hotel_agent = {
    "name": "hotel-agent",
    "description": "Searches for and books hotel rooms.",
    "system_prompt": "You are a hotel booking specialist.",
    "tools": [search_hotels, book_hotel],
}


@tool
def save_itinerary(trip_id: str, summary: str) -> str:
    """Persist the finalized trip itinerary to the traveler's account."""
    return itinerary_db.write(trip_id, summary)


agent = create_deep_agent(
    model="anthropic:claude-sonnet-4-6",
    tools=[save_itinerary],
    subagents=[flights_agent, hotel_agent],
    backend=sandbox_backend,
    interrupt_on={
        "book_flight": True,
        "book_hotel": True,
    },
    checkpointer=MemorySaver(),
)
