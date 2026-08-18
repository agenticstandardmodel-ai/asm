import os

from asm.extraction import extract

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "react_search_agent.py")


def test_generic_adapter_classifies_read_and_write_tools():
    identity = extract(FIXTURE)
    assert set(identity.composites) == {"agent"}
    formula = identity["agent"].notation()
    assert "(R_t+E_x)" in formula  # search_docs -> read against the help-center API
    assert "(W_t+D_b)" in formula  # update_account -> write against the accounts store
    assert formula.startswith("E_s-(G_c·W_m·")
    assert formula.endswith("(C_t+E_x))")  # response channel


def test_generic_adapter_has_input_boundary():
    identity = extract(FIXTURE)
    assert identity["agent"].input_boundaries[0].notation() == "I_ext→E_s"


def test_generic_adapter_metadata_records_constructor():
    identity = extract(FIXTURE)
    assert identity["agent"].metadata["constructor"] == "create_react_agent"
