"""Scripted local model for the controlled fixture; no provider or credentials."""

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult


class ScriptedModel(BaseChatModel):
    @property
    def _llm_type(self):
        return "asm-snapshot-scripted-model"

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if any(isinstance(message, ToolMessage) for message in messages):
            message = AIMessage(content="Application recorded")
        else:
            message = AIMessage(content="", tool_calls=[{
                "name": "track_application",
                "args": {"record": {"application_id": "fixture-001", "status": "submitted"}},
                "id": "fixture-call-001", "type": "tool_call",
            }])
        return ChatResult(generations=[ChatGeneration(message=message)])
