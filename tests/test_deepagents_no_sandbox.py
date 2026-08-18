import os

from asm.extraction import extract

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "deepagent_no_sandbox.py")


def test_uncontained_fs_couplings_and_no_execute_tool():
    identity = extract(FIXTURE)
    formula = identity["main-agent"].notation()
    # file-system couplings present but not wrapped in a containment scope
    assert "(R_t+F_s)" in formula
    assert "(W_t+F_s)" in formula
    assert "⟨" not in formula  # no sandbox scope at all
    assert "C_e" not in formula  # no execute tool without a sandbox backend


def test_workflow_state_still_present_without_sandbox():
    identity = extract(FIXTURE)
    assert "W_s" in {e.symbol for e in identity["main-agent"].formula.elements()}


def test_no_subagents_means_no_delegation():
    identity = extract(FIXTURE)
    assert identity.delegations == []
    assert set(identity.composites) == {"main-agent"}
