"""A small support-triage agent, built with LangChain's create_agent --
the current, non-deprecated agent constructor as of LangChain 1.x.

Used both to build and run a real agent (Parts 1-2 of the demo notebook)
and as the source `asm` statically analyzes (Parts 3-5). The model is a
scripted fake (see ScriptedChatModel) so this file, and the notebook that
imports it, run with no API key and no network access.
"""

from langchain.agents import create_agent
from langchain_core.tools import tool
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel


class ScriptedChatModel(GenericFakeChatModel):
    """Plays back a fixed message script instead of calling a real LLM.
    bind_tools() is a no-op — the script doesn't change based on what
    tools are bound — which is what lets create_agent wire this in
    exactly like a real chat model, with no API key involved."""

    def bind_tools(self, tools, **kwargs):
        return self


@tool
def search_knowledge_base(query: str) -> str:
    """Search the internal knowledge base for an answer to a customer question."""
    return f"[kb result for: {query}]"


@tool
def find_and_archive_conversation(conversation_id: str) -> str:
    """Locate a resolved conversation thread and archive it."""
    return f"archived {conversation_id}"


@tool
def escalate_to_human(reason: str) -> str:
    """Escalate the current conversation to a human support agent."""
    return f"escalated: {reason}"


def build_agent(model):
    return create_agent(
        model=model,
        tools=[search_knowledge_base, find_and_archive_conversation, escalate_to_human],
    )
