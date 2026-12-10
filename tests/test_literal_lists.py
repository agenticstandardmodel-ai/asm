"""Imported lists, literal * expansion, and the CopilotKit-shaped release check."""

import os
import textwrap

from asm.cli import main
from asm.extraction import extract, extract_declared
from asm import requirements as req

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
MIXED = os.path.join(FIXTURES, "multifile", "mixed.py")
STARTER = os.path.join(FIXTURES, "copilotkit_starter", "main.py")


def _tree(base, files):
    for rel, body in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(body))
    return base


def test_handoff_mixed_case_now_includes_the_write(capsys):
    identity = extract(MIXED)
    assert identity.complete
    formula = identity["agent"].notation()
    assert formula == "E_s-(G_c·W_m·(R_t+E_x)·(W_t+D_b)·(C_t+E_x))"
    names = [t["name"] for t in identity["agent"].metadata["tools"]]
    assert names == ["search_docs", "save_note"]
    assert main(["diff", MIXED, "--fail-on-drift", "--fail-on-incomplete"]) == 0
    assert capsys.readouterr().out == "agent: no drift\n"
    # a write gate check now sees the write and fails it
    (r,) = req.evaluate_all(identity, [req.Gate("W_t")])
    assert not r.satisfied


def test_unpacked_and_concatenated_lists_preserve_order(tmp_path):
    base = _tree(
        tmp_path,
        {
            "tools.py": """
                from langchain_core.tools import tool

                @tool
                def get_a(x: str):
                    \"\"\"Read a.\"\"\"
                    return api.get(x)

                @tool
                def delete_b(x: str):
                    \"\"\"Delete b.\"\"\"
                    return records_db.delete(x)

                @tool
                def run_c(x: str):
                    \"\"\"Run c.\"\"\"
                    return api.run(x)

                READS = (get_a,)
                WRITES = [delete_b]
                """,
            "agent.py": """
                from langchain.agents import create_agent
                import tools as t
                from tools import READS, WRITES

                BASE = READS + WRITES
                agent = create_agent(model="m", tools=[*BASE, *[t.run_c]])
                """,
        },
    )
    identity = extract(str(base / "agent.py"))
    assert identity.complete, identity.diagnostics
    assert [x["name"] for x in identity["agent"].metadata["tools"]] == ["get_a", "delete_b", "run_c"]


def test_unpacked_dynamic_expression_stays_unresolved(tmp_path):
    base = _tree(
        tmp_path,
        {
            "agent.py": """
                from langchain.agents import create_agent
                agent = create_agent(model="m", tools=[*registry.tools()])
                """
        },
    )
    (d,) = extract(str(base / "agent.py")).diagnostics
    assert d.expression == "*registry.tools()"


def test_starter_release_check_traces_all_four_tools():
    identity = extract(STARTER)
    tools = {t["name"]: t for t in identity["agent"].metadata["tools"]}
    assert list(tools) == ["query_data", "manage_todos", "get_todos", "generate_form"]
    assert tools["query_data"]["definition"].endswith(os.path.join("src", "query.py") + ":5")
    assert tools["manage_todos"]["definition"].endswith(os.path.join("src", "todos.py") + ":10")
    assert tools["get_todos"]["definition"].endswith(os.path.join("src", "todos.py") + ":16")
    assert tools["generate_form"]["definition"].endswith(os.path.join("src", "form.py") + ":5")
    assert tools["manage_todos"]["call_site"].endswith("main.py:12")


def test_starter_custom_middleware_is_unmodeled_in_effective_view_only():
    effective = extract(STARTER)
    (d,) = effective.diagnostics
    assert d.kind == "unmodeled" and d.subject == "middleware"
    assert d.expression == "StarterMiddleware()"
    # the declared inventory is complete; runtime coverage is not
    assert extract_declared(STARTER).complete
    assert not effective.complete


def test_capability_middleware_is_unmodeled(tmp_path):
    base = _tree(
        tmp_path,
        {
            "agent.py": """
                from langchain.agents import create_agent
                from langchain.agents.middleware import ShellToolMiddleware
                agent = create_agent(model="m", tools=[], middleware=[ShellToolMiddleware()])
                """
        },
    )
    identity = extract(str(base / "agent.py"))
    assert [d.subject for d in identity.diagnostics] == ["middleware"]
    assert main(["extract", str(base / "agent.py"), "--fail-on-incomplete"]) == 3


def test_supervised_agents_are_reported_unmodeled(tmp_path):
    base = _tree(
        tmp_path,
        {
            "agent.py": """
                from langgraph_supervisor import create_supervisor
                sup = create_supervisor([research_agent, math_agent], model="m")
                """
        },
    )
    identity = extract(str(base / "agent.py"))
    assert identity["agent"].metadata["tools"] == []
    assert identity.diagnostics[0].subject == "subagent"


def test_deepagents_uses_the_same_resolution(tmp_path):
    base = _tree(
        tmp_path,
        {
            "tools.py": """
                from langchain_core.tools import tool

                @tool
                def book_flight(x: str):
                    \"\"\"Book a flight.\"\"\"
                    return flight_api.book(x)

                EXTRA = [book_flight]
                """,
            "agent.py": """
                from deepagents import create_deep_agent
                from tools import EXTRA
                agent = create_deep_agent(tools=[*EXTRA, *load_more()], interrupt_on={"book_flight": True})
                """,
        },
    )
    identity = extract(str(base / "agent.py"))
    assert "(W_t+E_x)[gated]" in identity["main-agent"].notation()
    (d,) = identity.diagnostics
    assert d.expression == "*load_more()"
