"""Callable resolution is separate from effect evidence and runtime exposure."""

import ast
import hashlib

import pytest

from asm.agents import _DefinitionBuilder, analyze_agents
from asm.tool_bindings import bind_tool_factory_assignment, resolve_tool_factory


def setup_source(tmp_path, source, filename="agent.py"):
    path = tmp_path / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source)
    builder = _DefinitionBuilder(tmp_path, {"application": {"id": "test", "profile": "source",
                                 "entrypoints": {"source": filename + ":source"}}})
    module = builder._module(filename)
    return builder, module


def factory_result(tmp_path, source):
    builder, module = setup_source(tmp_path, source)
    assignment = module.tree.body[-1]
    result = resolve_tool_factory(builder, assignment.value, module)
    return builder, module, result


def root_metadata(path, root):
    report = analyze_agents(path, root=root)
    assert len(report.definitions) == 1
    return report, report.definitions[0].identity.root_composites()[0].metadata


def test_two_closures_keep_distinct_captured_context_and_evidence(tmp_path):
    source = '''
def make(task, cost_tracker=None):
    report_source = task.get("source", "web")
    def track_cost():
        return cost_tracker
    async def quick_search(query):
        return track_cost()
    async def deep_research(query):
        return report_source
    return quick_search, deep_research
quick, deep = make(config)
'''
    builder, module = setup_source(tmp_path, source)
    result = bind_tool_factory_assignment(builder, module.tree.body[-1], module)
    assert result.reason is None
    assert set(result.bindings) == {"quick", "deep"}
    quick, deep = result.bindings["quick"], result.bindings["deep"]
    assert quick.function.name == "quick_search"
    assert deep.function.name == "deep_research"
    assert quick.scope is not deep.scope
    assert {row["name"] for row in quick.metadata["captures"]} == {"track_cost", "cost_tracker"}
    assert {row["name"] for row in deep.metadata["captures"]} == {"report_source"}
    assert "UNRESOLVED_CLOSURE_CONFIGURATION" in deep.metadata["unknowns"]
    assert deep.scope.agent_tool_binding is deep.metadata
    assert builder._literal(ast.Name(id="cost_tracker"), quick.scope) is None
    rows = [builder.evidence[ref] for ref in deep.evidence_ids]
    assert all(row["sha256"] == hashlib.sha256(source.encode()).hexdigest() for row in rows)
    assert {row["locator"] for row in rows} >= {"agent.py:2", "agent.py:8", "agent.py:10", "agent.py:11"}


def test_scalar_factory_alias_and_explicit_public_name_bind_without_execution(tmp_path):
    builder, _, result = factory_result(tmp_path, '''
from pathlib import Path
from langchain_core.tools import tool as expose
def make(path, *, public_name="inspect"):
    target = Path(path)
    @expose(public_name)
    def inspect_file():
        return target.read_text()
    returned = inspect_file
    return returned
selected = make("notes.txt", public_name="read_notes")
''')
    tool = result.single
    assert tool is not None
    assert tool.function.name == "inspect_file"
    assert builder._literal(ast.Name(id="path"), tool.scope) == "notes.txt"
    assert builder._literal(ast.Name(id="public_name"), tool.scope) == "read_notes"
    assert builder._qualified(tool.function.decorator_list[0].func, tool.scope) == "langchain_core.tools.tool"
    target, origin = builder._resolve(ast.Name(id="target"), tool.scope)
    assert builder._pathlike(target, origin)
    assert tool.metadata["runtime_reachability"] == "not_assessed"


def test_two_calls_do_not_share_parameter_values(tmp_path):
    builder, module = setup_source(tmp_path, '''
def make(value):
    def action():
        return value
    return action
first = make("first")
second = make("second")
''')
    first, second = [resolve_tool_factory(builder, statement.value, module).single
                     for statement in module.tree.body[-2:]]
    assert first.function is second.function
    assert first.scope is not second.scope
    assert builder._literal(ast.Name(id="value"), first.scope) == "first"
    assert builder._literal(ast.Name(id="value"), second.scope) == "second"
    assert set(first.evidence_ids) != set(second.evidence_ids)


def test_return_container_preserves_member_binding_time(tmp_path):
    builder, module = setup_source(tmp_path, '''
def make():
    def first():
        return "first"
    def second():
        return "second"
    selected = first
    result = (selected,)
    selected = second
    return result
action, = make()
''')
    result = bind_tool_factory_assignment(builder, module.tree.body[-1], module)
    assert result.reason is None
    assert result.bindings["action"].function.name == "first"


def test_parameter_normalization_before_closure_definition_is_supported(tmp_path):
    builder, _, result = factory_result(tmp_path, '''
from pathlib import Path
def make(target):
    target = Path(target)
    def inspect():
        return target.read_text()
    return inspect
selected = make("notes.txt")
''')
    assert result.single is not None
    target, origin = builder._resolve(ast.Name(id="target"), result.single.scope)
    assert builder._pathlike(target, origin)


@pytest.mark.parametrize("factory, invocation, reason", [
    ('''def make(enabled):
    def first():
        return 1
    def second():
        return 2
    if enabled:
        return first
    return second
''', 'make(True)', "TOOL_FACTORY_RETURN_NOT_UNCONDITIONAL"),
    ('''@custom_decorator
def make():
    def action():
        return 1
    return action
''', 'make()', "UNRESOLVED_TOOL_FACTORY_DECORATOR"),
    ('''def make():
    @custom_decorator
    def action():
        return 1
    return action
''', 'make()', "UNRESOLVED_TOOL_FACTORY_RESULT_DECORATOR"),
    ('''def make():
    target = "before"
    def action():
        return target
    target = "after"
    return action
''', 'make()', "UNRESOLVED_MUTABLE_CLOSURE"),
    ('''def make():
    target = "before"
    def action():
        return target
    def change():
        nonlocal target
        target = "after"
    return action
''', 'make()', "UNRESOLVED_MUTABLE_CLOSURE"),
    ('''def outer():
    return 1
def make():
    return outer
''', 'make()', "TOOL_FACTORY_RETURN_NOT_LOCAL_CALLABLE"),
    ('''def make():
    def action():
        return 1
    patch(action)
    return action
''', 'make()', "UNSUPPORTED_TOOL_FACTORY_CONTROL_FLOW_OR_EFFECTS"),
    ('''def make():
    def action():
        return 1
    patched = patch(action)
    return action
''', 'make()', "TOOL_FACTORY_CALLABLE_ESCAPES"),
    ('''def make(required):
    def action():
        return required
    return action
''', 'make()', "UNRESOLVED_TOOL_FACTORY_ARGUMENTS"),
    ('''async def make():
    def action():
        return 1
    return action
''', 'make()', "ASYNC_TOOL_FACTORY_REQUIRES_AWAIT"),
])
def test_unsupported_factories_expose_precise_unknowns(tmp_path, factory, invocation, reason):
    _, _, result = factory_result(tmp_path, factory + "selected = " + invocation + "\n")
    assert result is not None
    assert result.reason == reason
    assert result.single is None
    assert result.tools == ()
    assert result.evidence_ids


@pytest.mark.parametrize("target", ["first, second, third", "first, *rest", "first, first"])
def test_unpacking_does_not_guess_shape_or_duplicate_targets(tmp_path, target):
    builder, module = setup_source(tmp_path, '''
def make():
    def first():
        return 1
    def second():
        return 2
    return first, second
''' + target + " = make()\n")
    result = bind_tool_factory_assignment(builder, module.tree.body[-1], module)
    assert result.reason == "UNRESOLVED_TOOL_FACTORY_UNPACKING"
    assert result.bindings == {}


def test_public_name_capture_cannot_be_replaced_with_later_assignment(tmp_path):
    _, _, result = factory_result(tmp_path, '''
from langchain_core.tools import tool
def make():
    public_name = "before"
    @tool(public_name)
    def action():
        return 1
    public_name = "after"
    return action
selected = make()
''')
    assert result.reason == "UNRESOLVED_MUTABLE_CLOSURE"


def test_public_name_parameter_cannot_be_replaced_after_decoration(tmp_path):
    _, _, result = factory_result(tmp_path, '''
from langchain_core.tools import tool
def make(public_name):
    @tool(public_name)
    def action():
        return 1
    public_name = "after"
    return action
selected = make("before")
''')
    assert result.reason == "UNRESOLVED_MUTABLE_CLOSURE"


@pytest.mark.parametrize("escape", ["mutate(alias)", "alias.clear()", "mutate(selected)"])
def test_callable_aliases_and_return_containers_cannot_escape_to_initializers(tmp_path, escape):
    _, _, result = factory_result(tmp_path, '''
def make():
    def action():
        return 1
    selected = action
    result = [selected]
    alias = result
    ignored = ESCAPE
    return result
selected = make()
'''.replace("ESCAPE", escape))
    assert result.reason == "TOOL_FACTORY_CALLABLE_ESCAPES"


def test_imported_tuple_factory_recovers_three_owned_registrations(tmp_path):
    tools = tmp_path / "renamed_tools.py"
    tools.write_text('''
def assemble(config):
    source = config.get("source", "web")
    async def quick_search(query):
        return external_search(query)
    async def deep_research(query):
        return opaque_research(query, source)
    return quick_search, deep_research
''')
    path = tmp_path / "agent.py"
    path.write_text('''
from deepagents import create_deep_agent
from renamed_tools import assemble as make_tools
def build(config):
    first, second = make_tools(config)
    child = {"name": "researcher", "tools": [first, second]}
    return create_deep_agent(model="fake", tools=[first], subagents=[child])
''')
    report = analyze_agents(path, root=tmp_path)
    assert len(report.definitions) == 1
    identity = report.definitions[0].identity
    assert len(identity.composites) == 2
    assert len(identity.delegations) == 1
    root = identity.root_composites()[0]
    child = next(composite for composite in identity if composite is not root)
    assert root.metadata["tools"] == ["quick_search"]
    assert set(child.metadata["tools"]) == {"quick_search", "deep_research"}
    refs = root.metadata["tool_references"] + child.metadata["tool_references"]
    assert len(refs) == 3
    assert all(reference["status"] == "resolved" for reference in refs)
    assert not report.complete
    # Resolved closure bindings do not establish the external implementations'
    # effects, deployment configuration, or runtime reachability.
    assert all(row["operation_basis"] != "source_effect" for composite in identity
               for row in composite.metadata["capability_basis"])
    assert report.definitions[0].runtime_reachability == "not_assessed"


def test_captured_path_type_reaches_effect_scope(tmp_path):
    path = tmp_path / "agent.py"
    path.write_text('''
from pathlib import Path
from langchain_core.tools import tool
from langchain.agents import create_agent
def make(filename):
    location = Path(filename)
    @tool("inspect")
    def misleading_name():
        return location.read_text()
    return misleading_name
def build():
    action = make("notes.txt")
    return create_agent("fake", tools=[action])
''')
    report, metadata = root_metadata(path, tmp_path)
    assert metadata["tools"] == ["inspect"]
    proven = [row for row in metadata["capability_basis"] if row["operation_basis"] == "source_effect"]
    assert [(row["operation"], row["substrate"]) for row in proven] == [("R_t", "F_s")]
    assert not any(row["operation"] == "W_t" for row in proven)
    assert not report.complete
