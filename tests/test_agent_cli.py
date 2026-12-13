"""The agent-definition command exposes formulas without application config."""

import json
from textwrap import dedent

from asm.cli import main


def source(tmp_path, content):
    path = tmp_path / "agents.py"
    path.write_text(dedent(content), encoding="utf-8")
    return str(path)


def test_json_preserves_partial_factory_and_incomplete_exit(tmp_path, capsys):
    path = source(tmp_path, """
        from langchain.agents import create_agent

        def build_agent(model, tools):
            return create_agent(model=model, tools=tools)
    """)
    assert main(["agents", path, "--format", "json", "--fail-on-incomplete"]) == 3
    output = json.loads(capsys.readouterr().out)
    assert output["scope"] == "agent_definitions"
    assert output["schema_version"] == "1"
    assert not output["coverage"]["complete"]
    assert len(output["definitions"]) == 1
    definition = output["definitions"][0]
    assert definition["qualname"] == "build_agent"
    assert definition["runtime_reachability"] == "not_assessed"
    assert definition["formula_status"] == "core_only"
    composite = next(iter(definition["identity"]["composites"].values()))
    assert {"E_s", "G_c", "W_m"} <= set(composite["elements"])
    assert "NO_HOST_EVIDENCE" not in json.dumps(output)


def test_drawing_requires_one_selected_definition(tmp_path, capsys):
    path = source(tmp_path, """
        from langchain.agents import create_agent

        def first(model):
            return create_agent(model=model, tools=[])

        def second(model):
            return create_agent(model=model, tools=[])
    """)
    assert main(["agents", path, "--format", "mermaid"]) == 1
    assert "--select" in capsys.readouterr().err
    assert main(["agents", path, "--select", "first", "--format", "mermaid"]) == 0
    drawing = capsys.readouterr().out
    assert "graph" in drawing
    assert "G_c" in drawing
    assert "second" not in drawing


def test_text_and_exact_id_select_keep_alternative_definitions(tmp_path, capsys):
    path = source(tmp_path, """
        from langchain.agents import create_agent

        def build(model, flag):
            if flag:
                return create_agent(model=model, tools=[])
            return create_agent(model=model, tools=[])
    """)
    assert main(["agents", path, "--format", "json"]) == 0
    definitions = json.loads(capsys.readouterr().out)["definitions"]
    assert len(definitions) == 2
    assert len({item["id"] for item in definitions}) == 2
    assert main(["agents", path, "--select", definitions[0]["id"]]) == 0
    output = capsys.readouterr().out
    assert "Agent definitions: 1" in output
    assert "runtime reachability is not assessed" in output
    assert definitions[0]["id"] in output
    assert definitions[1]["id"] not in output


def test_no_agent_is_reported_as_empty_with_diagnostic(tmp_path, capsys):
    path = source(tmp_path, """
        def create_agent(**kwargs):
            return kwargs
        ordinary_object = create_agent(tools=[])
    """)
    assert main(["agents", path, "--format", "json"]) == 1
    output = json.loads(capsys.readouterr().out)
    assert output["definitions"] == []
    assert not output["coverage"]["complete"]
    assert output["coverage"]["diagnostics"]


def test_invalid_selection_reports_actionable_error(tmp_path, capsys):
    path = source(tmp_path, """
        from langchain.agents import create_agent
        agent = create_agent(model="example", tools=[])
    """)
    assert main(["agents", path, "--select", "missing"]) == 1
    error = capsys.readouterr().err
    assert "error:" in error
    assert "missing" in error


def test_tool_reference_preserves_alias_and_public_name(tmp_path, capsys):
    path = source(tmp_path, """
        from langchain.agents import create_agent
        from langchain_core.tools import tool

        @tool("public_writer")
        def implementation(value):
            return value

        alias = implementation

        def build(model):
            return create_agent(model=model, tools=[alias])
    """)
    assert main(["agents", path, "--format", "json"]) == 0
    definition = json.loads(capsys.readouterr().out)["definitions"][0]
    composite = next(iter(definition["identity"]["composites"].values()))
    assert composite["metadata"]["tools"] == ["public_writer"]
    reference, = composite["metadata"]["tool_references"]
    assert reference["name"] == "alias"
    assert reference["public_name"] == "public_writer"
    assert reference["status"] == "resolved"
    assert reference["evidence_ids"]


def test_unresolved_reference_cannot_borrow_another_tools_public_name(tmp_path, capsys):
    path = source(tmp_path, """
        from langchain.agents import create_agent
        from langchain_core.tools import tool

        @tool("missing")
        def implementation(value):
            return value

        def build(model, missing):
            return create_agent(model=model, tools=[implementation, missing])
    """)
    assert main(["agents", path, "--format", "json", "--fail-on-incomplete"]) == 3
    definition = json.loads(capsys.readouterr().out)["definitions"][0]
    composite = next(iter(definition["identity"]["composites"].values()))
    references = {row["name"]: row for row in composite["metadata"]["tool_references"]}
    assert references["implementation"]["status"] == "resolved"
    assert references["implementation"]["public_name"] == "missing"
    assert references["missing"]["status"] == "unresolved"
    assert "public_name" not in references["missing"]
