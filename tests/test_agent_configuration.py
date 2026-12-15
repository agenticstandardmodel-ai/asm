"""Explicit literal configuration scopes must change exposure conservatively."""

import json

import pytest

from asm import analyze_agents
from asm.cli import main


SOURCE = '''from pathlib import Path
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool
DATA = Path("notes.txt")
@tool
def read_note():
    return DATA.read_text()
@tool
def save_note(value):
    DATA.write_text(value)
def build(config):
    if config["write"]:
        tools = [read_note, save_note]
    else:
        tools = [read_note]
    middleware = [HumanInTheLoopMiddleware(interrupt_on={"save_note": True})] if config.get("approval", False) else []
    return create_agent("fake", tools=tools, middleware=middleware)
'''


def write(tmp_path, source=SOURCE):
    path = tmp_path / "agent.py"
    path.write_text(source)
    return path


def test_literal_config_selects_tool_inventory_and_records_exact_scope(tmp_path):
    path = write(tmp_path)
    unresolved = analyze_agents(path, root=tmp_path, select="build").definitions[0]
    read = analyze_agents(path, root=tmp_path, select="build", bindings={"config": {"write": False}}).definitions[0]
    write_def = analyze_agents(path, root=tmp_path, select="build", bindings={"config": {"write": True, "approval": True}}).definitions[0]
    assert unresolved.formula_status == "core_only"
    read_formula = read.identity.root_composites()[0].notation()
    write_formula = write_def.identity.root_composites()[0].notation()
    assert "R_t+F_s" in read_formula and "W_t" not in read_formula
    assert "(W_t+F_s)[gated]" in write_formula
    assert read.configuration["parameters"] == {"config": {"write": False}}
    assert write_def.configuration["parameters"] == {"config": {"write": True, "approval": True}}
    config_evidence = [row for row in read.evidence if row["type"] == "configuration"]
    assert len(config_evidence) == 1 and config_evidence[0]["sha256"]
    assert config_evidence[0]["id"] in read.configuration["evidence_ids"]
    assert read.configuration["runtime_reachability"] == "not_assessed"


def test_partial_parameters_leave_missing_configuration_unknown(tmp_path):
    path = write(tmp_path)
    result = analyze_agents(path, root=tmp_path, select="build", bindings={"config": {"approval": True}})
    definition = result.definitions[0]
    assert definition.formula_status == "core_only"
    assert not definition.complete
    assert any(row["reason"] == "UNRESOLVED_TOOL_INVENTORY" for row in definition.coverage)


def test_early_return_alternative_is_selected_without_tool_union(tmp_path):
    source = SOURCE[:SOURCE.index('def build(config):')] + '''def build(config):
    if config["write"]:
        return create_agent("fake", tools=[save_note])
    return create_agent("fake", tools=[read_note])
'''
    path = write(tmp_path, source)
    for value, included, excluded in [(True, "W_t", "R_t"), (False, "R_t", "W_t")]:
        result = analyze_agents(path, root=tmp_path, select="build", bindings={"config": {"write": value}})
        assert len(result.definitions) == 1
        formula = result.definitions[0].identity.root_composites()[0].notation()
        assert included in formula and excluded not in formula


@pytest.mark.parametrize("bindings", [{"missing": 1}, {"config": float("nan")}, {"config": object()}, [1, 2]])
def test_invalid_bindings_fail_without_target_execution(tmp_path, bindings):
    with pytest.raises(ValueError):
        analyze_agents(write(tmp_path), root=tmp_path, select="build", bindings=bindings)


def test_bindings_require_single_named_scope(tmp_path):
    with pytest.raises(ValueError, match="lexical"):
        analyze_agents(write(tmp_path), root=tmp_path, bindings={"config": {"write": True}})


def test_cli_uses_bindings_file_and_keeps_unknowns(tmp_path, capsys):
    path = write(tmp_path)
    binding_path = tmp_path / "read.json"
    binding_path.write_text(json.dumps({"config": {"write": False}}))
    assert main(["agents", str(path), "--select", "build", "--bindings", str(binding_path), "--format", "json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["definitions"][0]["configuration"]["status"] == "supplied"
    composite = next(iter(data["definitions"][0]["identity"]["composites"].values()))
    assert "W_t" not in composite["formula"]


@pytest.mark.parametrize("mutation", [
    'config["write"] = True',
    'config.update({"write": True})',
    'mutate(config)',
    'mutate([config])',
    'alias = config\n    alias["write"] = True',
])
def test_mutated_or_escaped_configuration_cannot_select_stale_read_only_inventory(tmp_path, mutation):
    path = write(tmp_path, SOURCE.replace('def build(config):', 'def build(config):\n    ' + mutation))
    definition = analyze_agents(path, root=tmp_path, select="build", bindings={"config": {"write": False}}).definitions[0]
    assert definition.formula_status == "core_only"
    assert not definition.complete
    assert any(row["reason"] == "SUPPLIED_CONFIGURATION_MAY_BE_MUTATED" for row in definition.coverage)


@pytest.mark.parametrize("alias", ['config["nested"]', 'config.get("nested")'])
def test_nested_config_alias_mutation_invalidates_source_scenario(tmp_path, alias):
    source = SOURCE.replace('def build(config):', 'def build(config):\n    nested = ' + alias + '\n    nested["write"] = True')
    source = source.replace('if config["write"]:', 'if config["nested"]["write"]:')
    definition = analyze_agents(write(tmp_path, source), root=tmp_path, select="build",
                               bindings={"config": {"nested": {"write": False}}}).definitions[0]
    assert definition.formula_status == "core_only"
    assert not definition.complete


def test_possible_branch_mutation_invalidates_bound_configuration(tmp_path):
    source = SOURCE.replace('def build(config):', 'def build(config, flag):\n    if flag:\n        config["write"] = True')
    definition = analyze_agents(write(tmp_path, source), root=tmp_path, select="build",
                               bindings={"config": {"write": False}}).definitions[0]
    assert definition.formula_status == "core_only"
    assert not definition.complete


def test_mutating_predicate_cannot_use_stale_config_inside_branch(tmp_path):
    source = SOURCE[:SOURCE.index('def build(config):')] + '''def build(config):
    if mutate(config):
        tools = [save_note] if config["write"] else [read_note]
        return create_agent("fake", tools=tools)
'''
    definition = analyze_agents(write(tmp_path, source), root=tmp_path, select="build",
                               bindings={"config": {"write": False}}).definitions[0]
    assert definition.formula_status == "core_only"
    assert not definition.complete
