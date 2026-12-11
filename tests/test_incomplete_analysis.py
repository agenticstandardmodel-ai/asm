"""Incomplete analysis is reported, never presented as a clean result.

Reproductions from the multi-file LangChain handoff: a constructor whose
tools are imported or unpacked from another file must be recognized, must
keep the entries ASM did resolve, and must report each unresolved
reference with a reason and file:line. A comparison over an incomplete
identity must not print a bare "no drift".
"""

import json
import os
import textwrap

from asm.cli import main
from asm.extraction import extract, extract_declared
from asm import requirements as req

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
MULTI = os.path.join(FIXTURES, "multifile")
IMPORTED_ONLY = os.path.join(MULTI, "imported_only.py")
# The unpacked entry is a factory call, so it stays unresolved even with
# cross-file resolution. (mixed.py itself resolves fully; see
# test_literal_lists.py.)
MIXED = os.path.join(MULTI, "dynamic_extra.py")
GENERIC = os.path.join(FIXTURES, "react_search_agent.py")
GATED = os.path.join(FIXTURES, "gated_middleware_agent.py")


def _write(tmp_path, name, body):
    p = tmp_path / name
    p.write_text(textwrap.dedent(body))
    return str(p)


# --- recognition is separate from tool resolution ---

def test_import_only_constructor_is_recognized():
    identity = extract(IMPORTED_ONLY)
    assert set(identity.composites) == {"agent"}
    assert identity["agent"].metadata["constructor"] == "create_agent"


def test_no_constructor_is_still_an_extraction_failure(tmp_path, capsys):
    src = _write(tmp_path, "plain.py", "from tools import save_note\nx = [save_note]\n")
    assert main(["extract", src]) == 1
    assert "no registered adapter" in capsys.readouterr().err


def test_known_empty_tool_list_is_complete(tmp_path):
    src = _write(
        tmp_path,
        "empty.py",
        """
        from langchain.agents import create_agent
        agent = create_agent(model="m", tools=[])
        """,
    )
    identity = extract(src)
    assert identity.complete
    assert identity["agent"].notation() == "E_s-(G_c·W_m·(C_t+E_x))"


def test_absent_tool_argument_is_known_empty(tmp_path):
    src = _write(
        tmp_path,
        "absent.py",
        """
        from langchain.agents import create_agent
        agent = create_agent(model="m")
        """,
    )
    assert extract(src).complete


# --- unresolved references keep known entries and carry locations ---

def test_mixed_list_keeps_known_tool_and_reports_unpacked_entry():
    identity = extract(MIXED)
    assert "(R_t+E_x)" in identity["agent"].notation()
    assert not identity.complete
    (d,) = identity.diagnostics
    assert d.kind == "unresolved"
    assert d.expression == "*load_tools('notes')"
    assert d.file.endswith("dynamic_extra.py") and d.line == 12
    assert d.reason


def test_dynamic_entries_are_reported(tmp_path):
    src = _write(
        tmp_path,
        "dynamic.py",
        """
        from langchain.agents import create_agent
        from langchain_core.tools import tool

        @tool
        def search_docs(q: str):
            \"\"\"Search docs.\"\"\"
            return api.search(q)

        built = make_tool("x")
        agent = create_agent(model="m", tools=[search_docs, built, Factory().tool(), undefined_name])
        """,
    )
    identity = extract(src)
    exprs = {d.expression for d in identity.diagnostics}
    assert exprs == {"built", "Factory().tool()", "undefined_name"}
    assert "(R_t+E_x)" in identity["agent"].notation()


def test_kwargs_spread_without_tools_is_reported(tmp_path):
    src = _write(
        tmp_path,
        "spread.py",
        """
        from langchain.agents import create_agent
        config = build_config()
        agent = create_agent(model="m", **config)
        """,
    )
    identity = extract(src)
    assert not identity.complete
    assert "**" in identity.diagnostics[0].reason


def test_plain_function_in_tool_list_resolves(tmp_path):
    src = _write(
        tmp_path,
        "plain_fn.py",
        """
        from langchain.agents import create_agent

        def delete_record(record_id: str):
            \"\"\"Delete a record.\"\"\"
            return records_db.delete(record_id)

        agent = create_agent(model="m", tools=[delete_record])
        """,
    )
    identity = extract(src)
    assert identity.complete
    assert "(W_t+D_b)" in identity["agent"].notation()


# --- approval policies ---

def test_unresolved_policy_is_not_an_unconditional_gate(tmp_path):
    src = _write(
        tmp_path,
        "policy.py",
        """
        import os
        from langchain.agents import create_agent
        from langchain.agents.middleware import HumanInTheLoopMiddleware
        from langchain_core.tools import tool

        @tool
        def send_payment(amount: int):
            \"\"\"Send a payment.\"\"\"
            return bank_api.send(amount)

        agent = create_agent(
            model="m",
            tools=[send_payment],
            middleware=[HumanInTheLoopMiddleware(interrupt_on={"send_payment": os.environ.get("GATE") == "1"})],
        )
        """,
    )
    identity = extract(src)
    assert "[gated]" not in identity["agent"].notation()
    assert any(d.subject == "approval-policy" for d in identity.diagnostics)


def test_policy_value_bound_to_unknown_name_is_not_a_gate(tmp_path):
    src = _write(
        tmp_path,
        "policy_name.py",
        """
        from langchain.agents import create_agent
        from langchain.agents.middleware import HumanInTheLoopMiddleware
        from langchain_core.tools import tool
        from settings import APPROVE

        @tool
        def send_payment(amount: int):
            \"\"\"Send a payment.\"\"\"
            return bank_api.send(amount)

        agent = create_agent(
            model="m",
            tools=[send_payment],
            middleware=[HumanInTheLoopMiddleware(interrupt_on={"send_payment": APPROVE})],
        )
        """,
    )
    identity = extract(src)
    assert "[gated]" not in identity["agent"].notation()
    assert not identity.complete


# --- comparison and requirements ---

def test_diff_qualifies_no_drift_when_incomplete(capsys):
    assert main(["diff", MIXED, "--fail-on-drift"]) == 0
    captured = capsys.readouterr()
    assert "agent: no drift\n" not in captured.out
    assert "analyzed portion" in captured.out
    assert "*load_tools" in captured.err


def test_diff_complete_result_output_is_unchanged(capsys):
    assert main(["diff", GENERIC, "--fail-on-drift"]) == 0
    captured = capsys.readouterr()
    assert captured.out == "agent: no drift\n"
    assert "INCOMPLETE" not in captured.err


def test_fail_on_incomplete_exits_three(capsys):
    assert main(["diff", MIXED, "--fail-on-incomplete"]) == 3
    assert main(["extract", MIXED, "--fail-on-incomplete"]) == 3
    assert main(["diff", GENERIC, "--fail-on-incomplete"]) == 0


def test_known_drift_and_unresolved_are_both_preserved(tmp_path, capsys):
    src = _write(
        tmp_path,
        "drift_plus_gap.py",
        """
        from langchain.agents import create_agent
        from langchain.agents.middleware import HumanInTheLoopMiddleware
        from langchain_core.tools import tool
        from tools import EXTRA

        @tool
        def send_payment(amount: int):
            \"\"\"Send a payment.\"\"\"
            return bank_api.send(amount)

        agent = create_agent(
            model="m",
            tools=[send_payment, *EXTRA],
            middleware=[HumanInTheLoopMiddleware(interrupt_on={"send_payment": True})],
        )
        """,
    )
    (report,) = req.diff(extract_declared(src), extract(src))
    assert report.drifted and not report.complete
    # drift wins the exit code; JSON carries both facts
    assert main(["diff", src, "--fail-on-drift", "--fail-on-incomplete"]) == 2
    capsys.readouterr()
    assert main(["diff", src, "--fail-on-incomplete"]) == 3
    capsys.readouterr()
    main(["diff", src, "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["drifted"] is True and payload["complete"] is False
    assert payload["reports"][0]["diagnostics"][0]["expression"] == "*EXTRA"


def test_extract_json_exposes_coverage(capsys):
    main(["extract", MIXED, "--format", "json"])
    payload = json.loads(capsys.readouterr().out)
    assert payload["coverage"]["complete"] is False
    assert payload["coverage"]["diagnostics"][0]["line"] == 12
    main(["extract", GENERIC, "--format", "json"])
    assert json.loads(capsys.readouterr().out)["coverage"] == {"complete": True, "diagnostics": []}


def test_requirement_pass_is_qualified_when_incomplete():
    results = req.evaluate_all(extract(MIXED), [req.NoCoupling("W_t")])
    assert results[0].satisfied and results[0].incomplete
    assert "analysis incomplete" in str(results[0])
    clean = req.evaluate_all(extract(GENERIC), [req.NoCoupling("C_e")])
    assert not clean[0].incomplete


def test_import_only_tool_is_reported_unresolved_in_single_file_mode():
    identity = extract(open(IMPORTED_ONLY).read())  # raw source, no path context
    (d,) = identity.diagnostics
    assert d.expression == "save_note"
    assert "from tools import save_note" in d.reason
