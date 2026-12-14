"""Independent negative controls for source effects and configuration scope."""

import pytest

from asm import analyze_agents


HEADER = '''from pathlib import Path
from langchain.agents import create_agent
from langchain_core.tools import tool
TRACKER = Path("tracker.txt")
'''


def inspect_effects(tmp_path, body):
    path = tmp_path / "agent.py"
    path.write_text(HEADER + "@tool\ndef inspect():\n" + body +
                    'agent = create_agent("fake", tools=[inspect])\n')
    definition = analyze_agents(path, root=tmp_path).definitions[0]
    metadata = definition.identity.root_composites()[0].metadata
    proof = [row for row in metadata["capability_basis"] if row["operation_basis"] == "source_effect"]
    return proof, metadata["tool_effect_coverage"][0]


@pytest.mark.parametrize("body, closed_empty", [
    pytest.param('    yield TRACKER.read_text()\n', False, id="generator-body-is-deferred"),
    pytest.param('    target = TRACKER\n    return (target := opaque_path()) and target.read_text()\n',
                 False, id="walrus-replaces-receiver"),
    pytest.param('    setattr(Path, "read_text", lambda self: "constant")\n    return TRACKER.read_text()\n',
                 False, id="setattr-patches-imported-method"),
    pytest.param('    opaque([TRACKER])\n    return TRACKER.read_text()\n',
                 False, id="receiver-escapes-in-container"),
    pytest.param('    return 0 > 1 < TRACKER.write_text("changed")\n',
                 True, id="chained-comparison-short-circuits"),
    pytest.param('    assert False\n    TRACKER.write_text("changed")\n',
                 False, id="assert-prevents-fallthrough"),
    pytest.param('    try:\n        pass\n    finally:\n        return "constant"\n    TRACKER.write_text("changed")\n',
                 False, id="finally-return-prevents-fallthrough"),
])
def test_unsupported_or_mutated_paths_are_not_source_proven(tmp_path, body, closed_empty):
    proof, coverage = inspect_effects(tmp_path, body)
    assert proof == []
    assert coverage["complete"] is closed_empty
    assert coverage["closed_no_external_effects"] is closed_empty
    assert bool(coverage["unknowns"]) is not closed_empty


def test_filesystem_metadata_read_cannot_satisfy_no_external_effect_claim(tmp_path):
    proof, coverage = inspect_effects(tmp_path, '    return TRACKER.exists()\n')
    assert not coverage["closed_no_external_effects"]
    assert proof or not coverage["complete"]


@pytest.mark.parametrize("expression", ['False and TRACKER.write_text("changed")',
                                         'True or TRACKER.write_text("changed")'])
def test_literal_boolean_negative_controls_still_prove_empty_slice(tmp_path, expression):
    proof, coverage = inspect_effects(tmp_path, '    return ' + expression + '\n')
    assert proof == []
    assert coverage["complete"]
    assert coverage["closed_no_external_effects"]


def test_direct_read_positive_control_retains_exact_operation(tmp_path):
    proof, coverage = inspect_effects(tmp_path, '    return TRACKER.read_text()\n')
    assert [(row["operation"], row["substrate"]) for row in proof] == [("R_t", "F_s")]
    assert coverage["supported_effect_sites"] == 1


CONFIG_SOURCE = HEADER + '''@tool
def read_note():
    return TRACKER.read_text()
@tool
def save_note():
    TRACKER.write_text("changed")
def build(config):
    return (config["write"] and create_agent("fake", tools=[save_note])) or create_agent("fake", tools=[read_note])
'''


def test_false_configuration_short_circuits_unreachable_agent_constructor(tmp_path):
    path = tmp_path / "agent.py"
    path.write_text(CONFIG_SOURCE)
    report = analyze_agents(path, root=tmp_path, select="build", bindings={"config": {"write": False}})
    assert len(report.definitions) == 1
    formula = report.definitions[0].identity.root_composites()[0].notation()
    assert "R_t+F_s" in formula
    assert "W_t" not in formula


def test_unknown_boolean_configuration_keeps_conditional_alternatives(tmp_path):
    path = tmp_path / "agent.py"
    path.write_text(CONFIG_SOURCE)
    report = analyze_agents(path, root=tmp_path, select="build")
    assert len(report.definitions) == 2
    assert all(definition.conditional and definition.context for definition in report.definitions)
    formulas = [definition.identity.root_composites()[0].notation() for definition in report.definitions]
    assert sum("W_t" in formula for formula in formulas) == 1
    assert sum("R_t" in formula for formula in formulas) == 1


@pytest.mark.parametrize("mutation, selector", [
    ('    alias = config["nested"]\n    alias["write"] = True\n', 'config["nested"]["write"]'),
    ('    alias = config.get("nested")\n    alias["write"] = True\n', 'config["nested"]["write"]'),
    ('    if flag:\n        config["write"] = True\n', 'config["write"]'),
    ('    def helper(value=mutate(config)):\n        pass\n', 'config["write"]'),
    ('    @mutate(config)\n    def helper():\n        pass\n', 'config["write"]'),
])
def test_nested_or_conditional_configuration_mutation_keeps_inventory_unknown(tmp_path, mutation, selector):
    path = tmp_path / "agent.py"
    definitions = CONFIG_SOURCE[:CONFIG_SOURCE.index("def build(config):")]
    path.write_text(definitions + 'def build(config, flag):\n' + mutation +
                    '    if ' + selector + ':\n        tools = [save_note]\n' +
                    '    else:\n        tools = [read_note]\n' +
                    '    return create_agent("fake", tools=tools)\n')
    report = analyze_agents(path, root=tmp_path, select="build", bindings={
        "config": {"write": False, "nested": {"write": False}},
    })
    assert len(report.definitions) == 1
    definition = report.definitions[0]
    assert not report.complete
    reasons = {row["reason"] for row in definition.coverage if row["status"] == "unknown"}
    assert {"SUPPLIED_CONFIGURATION_MAY_BE_MUTATED", "UNRESOLVED_TOOL_INVENTORY"} <= reasons
