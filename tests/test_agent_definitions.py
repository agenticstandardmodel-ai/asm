"""Independent semantic checks for source-scoped agent definition formulas."""

import hashlib
import json

import pytest

from asm.agents import analyze_agents
from asm.boundary import InputBoundary
from asm.formula import Coupling, Gated


TOOLS = '''from langchain_core.tools import tool
NOTES = []
@tool
def save_note(value: str) -> str:
    NOTES.append(value)
    return "saved"
@tool
def read_note() -> str:
    return str(NOTES[-1])
'''


def write_source(tmp_path, source, name="agent.py"):
    path = tmp_path / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source)
    return path


def one_definition(tmp_path, source):
    report = analyze_agents(write_source(tmp_path, source), root=tmp_path)
    assert len(report.definitions) == 1
    return report, report.definitions[0]


def root_composite(definition):
    roots = definition.identity.root_composites()
    assert len(roots) == 1
    return roots[0]


def elements(composite):
    return {element.symbol for element in composite.formula.elements()}


def formula_nodes(node):
    yield node
    if isinstance(node, Gated):
        yield from formula_nodes(node.child)
    for child in getattr(node, "children", ()):
        yield from formula_nodes(child)


def assert_core(definition):
    composite = root_composite(definition)
    assert {"E_s", "G_c", "W_m", "C_t", "E_x"} <= elements(composite)
    assert Coupling("C_t", "E_x") in list(formula_nodes(composite.formula.root))
    assert composite.input_boundaries == [InputBoundary()]
    return composite


def test_required_config_and_opaque_assembly_preserve_core_without_host_claims(tmp_path):
    report, definition = one_definition(tmp_path, '''from langchain.agents import create_agent
def make(config):
    model = load_model(config)
    tools = discover_tools(config)
    return create_agent(model=model, tools=tools, middleware=build_middleware(config))
''')
    assert_core(definition)
    assert definition.qualname == "make"
    assert definition.constructor == "langchain.agents.create_agent"
    assert definition.framework == "langchain"
    assert definition.identity.kind == "declared"
    assert definition.formula_status == "core_only"
    assert not definition.complete and not report.complete
    assert definition.runtime_reachability == "not_assessed"
    assert definition.coverage
    assert all(row["area"] != "host" for row in definition.coverage)
    assert all(diagnostic.subject != "host" for diagnostic in definition.identity.diagnostics)


def test_partial_inventory_keeps_explicit_write_and_literal_gate(tmp_path):
    _, definition = one_definition(tmp_path, '''from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
''' + TOOLS + '''
def make(config):
    return create_agent(config["model"], tools=[*config["tools"], save_note], middleware=[
        HumanInTheLoopMiddleware(interrupt_on={"save_note": True}),
        UnknownMiddleware(),
    ])
''')
    composite = assert_core(definition)
    assert "W_t" in elements(composite)
    assert any(isinstance(node, Gated) and isinstance(node.child, Coupling) and
               node.child.operation == "W_t" for node in formula_nodes(composite.formula.root))
    assert definition.formula_status == "partial"
    assert not definition.complete
    assert {row["area"] for row in definition.coverage if row["status"] == "unknown"} >= {"tools", "framework"}


def test_conditional_alternatives_have_distinct_formulas_and_selection(tmp_path):
    path = write_source(tmp_path, '''from langchain.agents import create_agent
''' + TOOLS + '''
def make(config):
    if config["mode"] == "read":
        return create_agent(config["model"], tools=[read_note])
    else:
        return create_agent(config["model"], tools=[save_note])
''')
    report = analyze_agents(path, root=tmp_path)
    assert len(report.definitions) == 2
    first, second = sorted(report.definitions, key=lambda definition: definition.line)
    assert [first.id, second.id] == ["agent.py:make#1", "agent.py:make#2"]
    assert first.conditional and second.conditional
    assert first.context and second.context and first.context != second.context
    assert isinstance(first.context, tuple)
    assert "R_t" in elements(assert_core(first))
    assert "W_t" not in elements(root_composite(first))
    assert "W_t" in elements(assert_core(second))
    assert "R_t" not in elements(root_composite(second))
    assert len(analyze_agents(path, root=tmp_path, select="make").definitions) == 2
    selected = analyze_agents(path, root=tmp_path, select=second.id).definitions
    assert len(selected) == 1 and selected[0].id == second.id
    with pytest.raises(ValueError):
        analyze_agents(path, root=tmp_path, select="missing")


def test_module_constructors_are_not_reduced_to_first_ast_match(tmp_path):
    path = write_source(tmp_path, '''from langchain.agents import create_agent
''' + TOOLS + '''
reader = create_agent("fake", tools=[read_note])
writer = create_agent("fake", tools=[save_note])
''')
    definitions = analyze_agents(path, root=tmp_path).definitions
    assert len(definitions) == 2
    assert {definition.id for definition in definitions} == {"agent.py:<module>#1", "agent.py:<module>#2"}
    assert all(not definition.conditional for definition in definitions)
    operations = [elements(assert_core(definition)) for definition in definitions]
    assert any("R_t" in row and "W_t" not in row for row in operations)
    assert any("W_t" in row and "R_t" not in row for row in operations)


def test_early_return_alternative_marks_later_constructor_as_conditional(tmp_path):
    path = write_source(tmp_path, '''from langchain.agents import create_agent
''' + TOOLS + '''
def make(config):
    if config["bootstrap"]:
        return create_agent(config["model"], tools=[read_note])
    return create_agent(config["model"], tools=[save_note])
''')
    definitions = sorted(analyze_agents(path, root=tmp_path).definitions,
                         key=lambda definition: definition.line)
    assert len(definitions) == 2
    assert all(definition.conditional for definition in definitions)
    assert definitions[0].context != definitions[1].context
    assert "R_t" in elements(assert_core(definitions[0]))
    assert "W_t" not in elements(root_composite(definitions[0]))
    assert "W_t" in elements(assert_core(definitions[1]))
    assert "R_t" not in elements(root_composite(definitions[1]))


def test_method_identity_has_constructor_provenance_and_json_safe_metadata(tmp_path):
    source = '''from langchain.agents import create_agent
class Builder:
    def make(self, config):
        return create_agent(config["model"], tools=[])
'''
    path = write_source(tmp_path, source, "app/agent.py")
    report = analyze_agents(path, root=tmp_path)
    definition = report.definitions[0]
    assert definition.id == "app/agent.py:Builder.make#1"
    assert definition.qualname == "Builder.make"
    assert definition.path == "app/agent.py"
    assert definition.line == 4
    assert_core(definition)
    assert any(row["type"] == "source" and row["locator"] == "app/agent.py:4" and
               row["sha256"] == hashlib.sha256(source.encode()).hexdigest() for row in definition.evidence)
    serialized = report.to_dict()
    json.dumps(serialized)
    assert serialized["definitions"][0]["id"] == definition.id
    assert serialized["definitions"][0]["identity"] == definition.identity.to_dict()
    assert "root" not in serialized


@pytest.mark.parametrize("imports, expression", [
    ("from langchain.agents import create_agent as make_agent", "make_agent"),
    ("import langchain.agents as agents", "agents.create_agent"),
])
def test_qualified_import_aliases_identify_the_real_framework(tmp_path, imports, expression):
    source = imports + '''
def make(config):
    return CONSTRUCTOR(config["model"], tools=[])
'''.replace("CONSTRUCTOR", expression)
    _, definition = one_definition(tmp_path, source)
    assert definition.constructor == "langchain.agents.create_agent"
    assert_core(definition)


def test_local_constructor_alias_preserves_qualified_binding(tmp_path):
    _, definition = one_definition(tmp_path, '''from langchain.agents import create_agent
def make(config):
    build = create_agent
    return build(config["model"], tools=[])
''')
    assert definition.constructor == "langchain.agents.create_agent"
    assert_core(definition)


@pytest.mark.parametrize("source", [
    '''from langchain.agents import create_agent
def make(create_agent):
    return create_agent("fake", tools=[])
''',
    '''from langchain.agents import create_agent
def make():
    result = create_agent("fake", tools=[])
    create_agent = replacement
    return result
''',
    '''from langchain.agents import create_agent
def make(config):
    if config["override"]:
        create_agent = replacement
    return create_agent("fake", tools=[])
''',
    '''from langchain.agents import create_agent
create_agent = lambda *args, **kwargs: None
agent = create_agent("fake", tools=[])
''',
    '''from langchain.agents import create_agent
def make(config):
    return create_agent(config["model"], tools=[])
create_agent = lambda *args, **kwargs: None
''',
])
def test_shadowed_constructor_names_cannot_create_framework_formulas(tmp_path, source):
    report = analyze_agents(write_source(tmp_path, source), root=tmp_path)
    assert report.definitions == []
    assert not report.complete
    assert report.diagnostics


def test_unrelated_local_function_named_create_agent_is_not_framework_evidence(tmp_path):
    write_source(tmp_path, "def create_agent(*args, **kwargs): return {}\n", "fake.py")
    path = write_source(tmp_path, '''from fake import create_agent
agent = create_agent("fake", tools=[])
''')
    report = analyze_agents(path, root=tmp_path)
    assert report.definitions == []
    assert not report.complete


def test_replaced_framework_module_attribute_cannot_define_a_langchain_agent(tmp_path):
    path = write_source(tmp_path, '''import langchain.agents as agents
def make(config):
    return agents.create_agent(config["model"], tools=[])
agents.create_agent = lambda *args, **kwargs: None
''')
    report = analyze_agents(path, root=tmp_path)
    assert report.definitions == []
    assert not report.complete


@pytest.mark.parametrize("body", [
    '''    if config["dynamic"]:
        tools = load_tools(config)
    return create_agent(config["model"], tools=tools)
''',
    '''    result = create_agent(config["model"], tools=tools)
    tools = []
    return result
''',
])
def test_conditional_or_future_local_tools_do_not_reuse_same_named_global(tmp_path, body):
    _, definition = one_definition(tmp_path, '''from langchain.agents import create_agent
''' + TOOLS + '''
tools = [save_note]
def make(config):
''' + body)
    assert "W_t" not in elements(assert_core(definition))
    assert not definition.complete
    assert any(row["area"] == "tools" and row["status"] == "unknown" for row in definition.coverage)


@pytest.mark.parametrize("mutation", ["tools.clear()", "mutate(tools)"])
def test_mutated_local_tool_inventory_is_unknown_without_erasing_core(tmp_path, mutation):
    source = '''from langchain.agents import create_agent
''' + TOOLS + '''
def make(config):
    tools = [save_note]
    MUTATION
    return create_agent(config["model"], tools=tools)
'''.replace("MUTATION", mutation)
    _, definition = one_definition(tmp_path, source)
    assert "W_t" not in elements(assert_core(definition))
    assert not definition.complete
    assert definition.formula_status == "core_only"


def test_helper_cannot_leave_stale_module_tool_inventory(tmp_path):
    _, definition = one_definition(tmp_path, '''from langchain.agents import create_agent
''' + TOOLS + '''
tools = [save_note]
def mutate():
    tools.clear()
def make(config):
    mutate()
    return create_agent(config["model"], tools=tools)
''')
    assert "W_t" not in elements(assert_core(definition))
    assert not definition.complete


def test_nested_subagent_preserves_a2_and_relative_child_response_boundary(tmp_path):
    _, definition = one_definition(tmp_path, '''from deepagents import create_deep_agent
''' + TOOLS + '''
def make(config):
    return create_deep_agent(model=config["model"], tools=[], subagents=[{
        "name": "researcher", "description": "Read notes", "system_prompt": "Read notes",
        "tools": [read_note],
    }])
''')
    parent = assert_core(definition)
    assert "W_s" not in elements(parent)
    assert any(row["reason"] == "DEEPAGENTS_IMPLICIT_HARNESS_NOT_EXPANDED"
               for row in definition.coverage)
    assert len(definition.identity.delegations) == 1
    delegation = definition.identity.delegations[0]
    assert delegation.source == parent.name
    child = definition.identity[delegation.target]
    assert {"E_s", "G_c", "W_m", "R_t"} <= elements(child)
    assert "A_2" in delegation.notation()
    assert child.input_boundaries == []
    assert Coupling("C_t", "E_x") not in list(formula_nodes(child.formula.root))
    assert definition.formula_status == "partial"


def test_literal_runnable_child_also_has_parent_relative_response_boundary(tmp_path):
    path = write_source(tmp_path, '''from langchain.agents import create_agent
from deepagents import create_deep_agent
''' + TOOLS + '''
CHILD = create_agent("fake", tools=[read_note])
def make(config):
    return create_deep_agent(model=config["model"], tools=[], subagents=[{
        "name": "researcher", "runnable": CHILD,
    }])
''')
    selected = analyze_agents(path, root=tmp_path, select="make").definitions
    assert len(selected) == 1
    definition = selected[0]
    parent = assert_core(definition)
    assert len(definition.identity.delegations) == 1
    delegation = definition.identity.delegations[0]
    assert delegation.source == parent.name
    assert "A_2" in delegation.notation()
    child = definition.identity[delegation.target]
    assert {"E_s", "G_c", "W_m", "R_t"} <= elements(child)
    assert child.input_boundaries == []
    assert Coupling("C_t", "E_x") not in list(formula_nodes(child.formula.root))


def test_path_write_proves_filesystem_coupling_without_target_configuration(tmp_path):
    _, definition = one_definition(tmp_path, '''from pathlib import Path
from langchain.agents import create_agent
from langchain_core.tools import tool
RECORDS = Path("notes.json")
@tool
def read_note(value: str):
    RECORDS.write_text(value)
    return "written"
def make(config):
    return create_agent(config["model"], tools=[read_note])
''')
    composite = assert_core(definition)
    assert Coupling("W_t", "F_s") in list(formula_nodes(composite.formula.root))
    assert "R_t" not in elements(composite)


@pytest.mark.parametrize("binding", [
    '''class Writer:
    def write_text(self, value): return None
RECORDS = Writer()
''',
    '''class CustomPath(Path): pass
RECORDS = CustomPath("notes.json")
''',
    '''class Writer:
    def write_text(self, value): return None
Path = Writer
RECORDS = Path()
''',
])
def test_unknown_or_overridden_path_type_cannot_prove_filesystem_coupling(tmp_path, binding):
    _, definition = one_definition(tmp_path, '''from pathlib import Path
from langchain.agents import create_agent
from langchain_core.tools import tool
''' + binding + '''
@tool
def save_note(value: str):
    RECORDS.write_text(value)
    return "done"
agent = create_agent("fake", tools=[save_note])
''')
    composite = assert_core(definition)
    assert Coupling("W_t", "F_s") not in list(formula_nodes(composite.formula.root))


def test_replaced_path_write_method_cannot_prove_filesystem_coupling(tmp_path):
    _, definition = one_definition(tmp_path, '''from pathlib import Path
from langchain.agents import create_agent
from langchain_core.tools import tool
Path.write_text = lambda *args, **kwargs: None
RECORDS = Path("notes.json")
@tool
def save_note(value: str):
    RECORDS.write_text(value)
    return "done"
agent = create_agent("fake", tools=[save_note])
''')
    composite = assert_core(definition)
    assert Coupling("W_t", "F_s") not in list(formula_nodes(composite.formula.root))
    assert not definition.complete


@pytest.mark.parametrize("body", [
    '''    return "done"
    RECORDS.write_text(value)
''',
    '''    RECORDS.write_text(value)
    RECORDS = Path("later.json")
    return "done"
''',
    '''    if False:
        RECORDS.write_text(value)
    return "done"
''',
])
def test_unreachable_or_unbound_path_write_is_not_a_proven_filesystem_effect(tmp_path, body):
    _, definition = one_definition(tmp_path, '''from pathlib import Path
from langchain.agents import create_agent
from langchain_core.tools import tool
RECORDS = Path("notes.json")
@tool
def save_note(value: str):
''' + body + '''
agent = create_agent("fake", tools=[save_note])
''')
    composite = assert_core(definition)
    assert Coupling("W_t", "F_s") not in list(formula_nodes(composite.formula.root))


def test_source_discovery_does_not_execute_target_module(tmp_path):
    marker = tmp_path / "executed.txt"
    _, definition = one_definition(tmp_path, f'''from pathlib import Path
Path({str(marker)!r}).write_text("executed")
from langchain.agents import create_agent
def make(config):
    return create_agent(config["model"], tools=[])
''')
    assert_core(definition)
    assert not marker.exists()


@pytest.mark.parametrize("source", ["", "value = 1\n", "agent = unknown_factory()\n"])
def test_no_recognized_constructor_is_an_incomplete_empty_report(tmp_path, source):
    report = analyze_agents(write_source(tmp_path, source), root=tmp_path)
    assert report.definitions == []
    assert not report.complete
    assert report.diagnostics
