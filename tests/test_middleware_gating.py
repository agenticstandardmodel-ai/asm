"""Coverage for LangChainToolAgentAdapter's middleware-gate resolution.

Before this, `create_agent(..., middleware=[HumanInTheLoopMiddleware(
interrupt_on={"send_wire_transfer": True})])` extracted identical declared
and effective identity -- a real human-approval gate, LangChain 1.x's own
native mechanism for it, was completely invisible. Confirmed against a
literal probe agent before this fix existed: a wire-transfer tool showed
`(W_t+E_x)` with no `[gated]` marker and `no drift` on `asm diff`.
"""

import os

from asm.extraction import extract, extract_declared, extract_from_source
from asm import requirements as req

FIXTURE = os.path.join(os.path.dirname(__file__), "fixtures", "gated_middleware_agent.py")


def test_gated_tool_marked_gated_in_effective_identity():
    identity = extract(FIXTURE)
    formula = identity["agent"].notation()
    assert "(W_t+E_x)[gated]" in formula


def test_exempted_tool_not_marked_gated():
    """interrupt_on=False must be respected, not just interrupt_on absent."""
    identity = extract(FIXTURE)
    formula = identity["agent"].notation()
    assert "(R_t+D_b)[gated]" not in formula
    assert "(R_t+D_b)" in formula  # read_balance is still present, just ungated


def test_declared_identity_has_no_gate():
    """Gating is harness/middleware-supplied -- exactly like DeepAgents'
    interrupt_on -- so it must not appear in the declared identity, or
    there would be nothing for requirements.diff() to catch."""
    identity = extract_declared(FIXTURE)
    formula = identity["agent"].notation()
    assert "[gated]" not in formula


def test_diff_reports_the_gate_as_drift():
    declared = extract_declared(FIXTURE)
    effective = extract(FIXTURE)
    reports = req.diff(declared, effective)
    assert len(reports) == 1
    assert reports[0].drifted
    assert "[gated]" in reports[0].effective_formula
    assert "[gated]" not in reports[0].declared_formula


DYNAMIC_INTERRUPT_ON_SOURCE = '''
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool


@tool
def send_wire_transfer(account: str, amount: float) -> str:
    """Send a wire transfer to an external account."""
    return wire_api.send(account, amount)


GATES = build_gates_from_config()  # not a literal -- can't be resolved statically

agent = create_agent(
    model="anthropic:claude-sonnet-5",
    tools=[send_wire_transfer],
    middleware=[HumanInTheLoopMiddleware(interrupt_on=GATES)],
)
'''


def test_dynamically_built_interrupt_on_does_not_crash_or_falsely_gate():
    """A dynamically constructed interrupt_on dict can't be resolved
    statically. This must not crash, and -- per the same fail-safe
    direction as everywhere else in asm -- must not silently claim a gate
    exists that isn't visible in the literal source. It's allowed to
    understate protection here (a documented, accepted tradeoff shared
    with DeepAgentsAdapter's identical interrupt_on pattern); it must
    never overstate it."""
    identity = extract_from_source(DYNAMIC_INTERRUPT_ON_SOURCE)
    formula = identity["agent"].notation()
    assert "[gated]" not in formula


NO_MIDDLEWARE_KWARG_SOURCE = '''
from langchain.agents import create_agent
from langchain_core.tools import tool


@tool
def send_wire_transfer(account: str, amount: float) -> str:
    """Send a wire transfer to an external account."""
    return wire_api.send(account, amount)


agent = create_agent(model="anthropic:claude-sonnet-5", tools=[send_wire_transfer])
'''


def test_no_middleware_argument_does_not_crash():
    identity = extract_from_source(NO_MIDDLEWARE_KWARG_SOURCE)
    assert "[gated]" not in identity["agent"].notation()


NON_LITERAL_MIDDLEWARE_SOURCE = '''
from langchain.agents import create_agent
from langchain_core.tools import tool

MY_MIDDLEWARE = build_middleware_stack()  # not a list literal


@tool
def send_wire_transfer(account: str, amount: float) -> str:
    """Send a wire transfer to an external account."""
    return wire_api.send(account, amount)


agent = create_agent(model="anthropic:claude-sonnet-5", tools=[send_wire_transfer], middleware=MY_MIDDLEWARE)
'''


def test_non_literal_middleware_argument_does_not_crash():
    """MY_MIDDLEWARE = build_middleware_stack() (a function call, not a
    list) genuinely can't be resolved statically -- distinct from the
    variable-indirection tests below, where the variable *does* resolve
    to a literal and must be followed."""
    identity = extract_from_source(NON_LITERAL_MIDDLEWARE_SOURCE)
    assert "[gated]" not in identity["agent"].notation()


# --- one level of variable indirection: as common a style as tools=MY_TOOLS,
# which the adapter already resolves for the tool list itself. These three
# sources are identical except for *where* the indirection sits, so any one
# of them failing pins exactly which resolution step regressed.

MIDDLEWARE_LIST_VIA_VARIABLE_SOURCE = '''
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool


@tool
def send_wire_transfer(account: str, amount: float) -> str:
    """Send a wire transfer to an external account."""
    return wire_api.send(account, amount)


MIDDLEWARE = [
    HumanInTheLoopMiddleware(interrupt_on={"send_wire_transfer": True}),
]

agent = create_agent(model="anthropic:claude-sonnet-5", tools=[send_wire_transfer], middleware=MIDDLEWARE)
'''


def test_middleware_argument_via_module_level_variable_is_resolved():
    identity = extract_from_source(MIDDLEWARE_LIST_VIA_VARIABLE_SOURCE)
    assert "(W_t+E_x)[gated]" in identity["agent"].notation()


MIDDLEWARE_ITEM_VIA_VARIABLE_SOURCE = '''
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool


@tool
def send_wire_transfer(account: str, amount: float) -> str:
    """Send a wire transfer to an external account."""
    return wire_api.send(account, amount)


APPROVAL_GATE = HumanInTheLoopMiddleware(interrupt_on={"send_wire_transfer": True})

agent = create_agent(model="anthropic:claude-sonnet-5", tools=[send_wire_transfer], middleware=[APPROVAL_GATE])
'''


def test_middleware_list_element_via_module_level_variable_is_resolved():
    identity = extract_from_source(MIDDLEWARE_ITEM_VIA_VARIABLE_SOURCE)
    assert "(W_t+E_x)[gated]" in identity["agent"].notation()


INTERRUPT_ON_VIA_VARIABLE_SOURCE = '''
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool


@tool
def send_wire_transfer(account: str, amount: float) -> str:
    """Send a wire transfer to an external account."""
    return wire_api.send(account, amount)


GATES = {"send_wire_transfer": True}

agent = create_agent(
    model="anthropic:claude-sonnet-5",
    tools=[send_wire_transfer],
    middleware=[HumanInTheLoopMiddleware(interrupt_on=GATES)],
)
'''


def test_interrupt_on_via_module_level_variable_is_resolved():
    """This one already worked before the variable-indirection fix --
    literal_value() resolves a top-level Name through symtab on its own --
    but wasn't pinned by a test. Pin it now alongside its siblings above so
    all three indirection points are covered together."""
    identity = extract_from_source(INTERRUPT_ON_VIA_VARIABLE_SOURCE)
    assert "(W_t+E_x)[gated]" in identity["agent"].notation()


def test_undefined_middleware_name_does_not_crash():
    """middleware=SOMETHING_NOT_DEFINED_LOCALLY (e.g. imported from
    another module) -- symtab.get() returns None, must not crash."""
    source = '''
from langchain.agents import create_agent
from langchain_core.tools import tool
from some_shared_module import SHARED_MIDDLEWARE


@tool
def send_wire_transfer(account: str, amount: float) -> str:
    """Send a wire transfer to an external account."""
    return wire_api.send(account, amount)


agent = create_agent(model="anthropic:claude-sonnet-5", tools=[send_wire_transfer], middleware=SHARED_MIDDLEWARE)
'''
    identity = extract_from_source(source)
    assert "[gated]" not in identity["agent"].notation()
