"""Coverage for langchain.agents.create_agent -- the current, non-deprecated
agent constructor as of LangChain 1.x (langgraph.prebuilt.create_react_agent,
covered by test_generic_langchain_extraction.py, is formally deprecated in
its favor). Mirrors that test file's assertions on the older constructor,
against an otherwise-identical fixture, to confirm the two patterns extract
identically."""

import os

from asm.extraction import extract

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "create_agent_support.py")


def test_create_agent_is_recognized_and_classifies_read_and_write_tools():
    identity = extract(FIXTURE)
    assert set(identity.composites) == {"agent"}
    formula = identity["agent"].notation()
    assert "(R_t+E_x)" in formula  # search_docs -> read against the help-center API
    assert "(W_t+D_b)" in formula  # update_account -> write against the accounts store
    assert formula.startswith("E_s-(G_c·W_m·")
    assert formula.endswith("(C_t+E_x))")  # response channel


def test_create_agent_has_input_boundary():
    identity = extract(FIXTURE)
    assert identity["agent"].input_boundaries[0].notation() == "I_ext→E_s"


def test_create_agent_metadata_records_constructor():
    identity = extract(FIXTURE)
    assert identity["agent"].metadata["constructor"] == "create_agent"


def test_create_agent_and_create_react_agent_extract_identically():
    """The two constructors should be indistinguishable to asm -- both are
    just 'some LangChain agent constructor with a tools= list' as far as
    the generic adapter is concerned."""
    react_fixture = os.path.join(os.path.dirname(__file__), "fixtures", "react_search_agent.py")
    create_agent_identity = extract(FIXTURE)
    create_react_agent_identity = extract(react_fixture)
    assert create_agent_identity["agent"].notation() == create_react_agent_identity["agent"].notation()
