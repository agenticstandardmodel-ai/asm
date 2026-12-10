"""Bounded local import resolution.

Moving a tool into another file, or importing it under an alias, must not
change the formula or its approval annotation. Only locations change.
Resolution reads and parses local source; it never imports, executes, or
looks up target modules through importlib.
"""

import os
import sys
import textwrap

import pytest

from asm.cli import main
from asm.extraction import extract, extract_declared
from asm import requirements as req

MULTI = os.path.join(os.path.dirname(__file__), "fixtures", "multifile")


def _tree(base, files):
    for rel, body in files.items():
        p = base / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(textwrap.dedent(body))
    return base


SAVE_NOTE_INLINE = """
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware
from langchain_core.tools import tool

@tool("save_note")
def persist_note(text: str):
    \"\"\"Save a note.\"\"\"
    return notes_store.save(text)

agent = create_agent(
    model="m",
    tools=[persist_note],
    middleware=[HumanInTheLoopMiddleware(interrupt_on={"save_note": True})],
)
"""

SAVE_NOTE_MOVED = {
    "notes/__init__.py": "",
    "notes/writers.py": """
        from langchain_core.tools import tool

        @tool("save_note")
        def persist_note(text: str):
            \"\"\"Save a note.\"\"\"
            return notes_store.save(text)
        """,
    "agent.py": """
        from langchain.agents import create_agent
        from langchain.agents.middleware import HumanInTheLoopMiddleware
        from notes.writers import persist_note as note_writer

        agent = create_agent(
            model="m",
            tools=[note_writer],
            middleware=[HumanInTheLoopMiddleware(interrupt_on={"save_note": True})],
        )
        """,
}


def test_imported_only_tool_resolves_to_its_definition():
    identity = extract(os.path.join(MULTI, "imported_only.py"))
    assert identity.complete
    assert identity["agent"].notation() == "E_s-(G_c·W_m·(W_t+D_b)·(C_t+E_x))"
    (tool,) = identity["agent"].metadata["tools"]
    assert tool["name"] == "save_note"
    assert tool["definition"].endswith("tools.py:4")
    assert tool["reference"].endswith("imported_only.py:4")


def test_move_and_alias_preserve_element_and_gate(tmp_path):
    inline = tmp_path / "inline"
    inline.mkdir()
    (inline / "agent.py").write_text(textwrap.dedent(SAVE_NOTE_INLINE))
    moved = _tree(tmp_path / "moved", SAVE_NOTE_MOVED)

    a = extract(str(inline / "agent.py"))
    b = extract(str(moved / "agent.py"))
    assert a.complete and b.complete
    assert a["agent"].notation() == b["agent"].notation()
    assert "(W_t+D_b)[gated]" in b["agent"].notation()

    ta, tb = a["agent"].metadata["tools"][0], b["agent"].metadata["tools"][0]
    assert ta["name"] == tb["name"] == "save_note"
    assert ta["function"] == tb["function"] == "persist_note"
    assert tb["binding"] == "note_writer"
    assert "writers.py" in tb["definition"] and "agent.py" in tb["reference"]

    # gate requirement passes the same way in both layouts
    for ident in (a, b):
        (r,) = req.evaluate_all(ident, [req.Gate("W_t")])
        assert r.satisfied and not r.incomplete

    # declared view has no gate, so the gate is reported as drift in both
    for ident_path in (inline / "agent.py", moved / "agent.py"):
        (report,) = req.diff(extract_declared(str(ident_path)), extract(str(ident_path)))
        assert report.drifted and report.complete


def test_relative_import_and_module_attribute(tmp_path):
    base = _tree(
        tmp_path,
        {
            "app/__init__.py": "",
            "app/tools.py": """
                from langchain_core.tools import tool

                @tool
                def delete_record(record_id: str):
                    \"\"\"Delete a record.\"\"\"
                    return records_db.delete(record_id)

                @tool
                def search_docs(q: str):
                    \"\"\"Search docs.\"\"\"
                    return help_api.search(q)
                """,
            "app/agent.py": """
                from langchain.agents import create_agent
                from . import tools
                from .tools import search_docs as find

                agent = create_agent(model="m", tools=[find, tools.delete_record])
                """,
        },
    )
    identity = extract(str(base / "app" / "agent.py"))
    assert identity.complete, identity.diagnostics
    formula = identity["agent"].notation()
    assert "(R_t+E_x)" in formula and "(W_t+D_b)" in formula


def test_reexport_through_package_init(tmp_path):
    base = _tree(
        tmp_path,
        {
            "kit/__init__.py": "from .impl import save_note\n",
            "kit/impl.py": """
                from langchain_core.tools import tool

                @tool
                def save_note(text: str):
                    \"\"\"Save a note.\"\"\"
                    return notes_store.save(text)
                """,
            "agent.py": """
                from langchain.agents import create_agent
                from kit import save_note
                agent = create_agent(model="m", tools=[save_note])
                """,
        },
    )
    identity = extract(str(base / "agent.py"))
    assert identity.complete
    assert identity["agent"].metadata["tools"][0]["definition"].endswith("impl.py:5")


def test_missing_module_is_reported(tmp_path):
    base = _tree(
        tmp_path,
        {
            "agent.py": """
                from langchain.agents import create_agent
                from not_here import save_note
                agent = create_agent(model="m", tools=[save_note])
                """
        },
    )
    identity = extract(str(base / "agent.py"))
    (d,) = identity.diagnostics
    assert "not found under the project root" in d.reason
    assert d.line == 4


def test_third_party_import_is_reported_not_installed_or_imported(tmp_path):
    base = _tree(
        tmp_path,
        {
            "agent.py": """
                from langchain.agents import create_agent
                from langchain_community.tools import DuckDuckGoSearchRun
                agent = create_agent(model="m", tools=[DuckDuckGoSearchRun])
                """
        },
    )
    identity = extract(str(base / "agent.py"))
    assert not identity.complete
    assert "langchain_community" not in sys.modules


def test_import_cycle_is_reported(tmp_path):
    base = _tree(
        tmp_path,
        {
            "a.py": "from b import save_note\n",
            "b.py": "from a import save_note\n",
            "agent.py": """
                from langchain.agents import create_agent
                from a import save_note
                agent = create_agent(model="m", tools=[save_note])
                """,
        },
    )
    identity = extract(str(base / "agent.py"))
    (d,) = identity.diagnostics
    assert "cycle" in d.reason


def test_out_of_root_reference_is_reported(tmp_path):
    outside = _tree(
        tmp_path / "outside",
        {
            "shared_tools.py": """
                from langchain_core.tools import tool

                @tool
                def save_note(text: str):
                    \"\"\"Save a note.\"\"\"
                    return notes_store.save(text)
                """
        },
    )
    proj = _tree(
        tmp_path / "proj",
        {
            "agent.py": """
                from langchain.agents import create_agent
                from shared_tools import save_note
                agent = create_agent(model="m", tools=[save_note])
                """
        },
    )
    # a symlink inside the project that points outside the root
    os.symlink(outside / "shared_tools.py", proj / "shared_tools.py")
    identity = extract(str(proj / "agent.py"))
    (d,) = identity.diagnostics
    assert "outside the project root" in d.reason

    # relative import climbing above the root
    pkg = _tree(
        tmp_path / "proj2",
        {
            "agent.py": """
                from langchain.agents import create_agent
                from ..shared_tools import save_note
                agent = create_agent(model="m", tools=[save_note])
                """
        },
    )
    identity = extract(str(pkg / "agent.py"))
    assert "outside the project root" in identity.diagnostics[0].reason


def test_import_time_sentinel_is_never_executed(tmp_path):
    sentinel = tmp_path / "SENTINEL_EXECUTED"
    base = _tree(
        tmp_path / "proj",
        {
            "boom.py": f"""
                import pathlib
                pathlib.Path({str(sentinel)!r}).write_text("ran")
                raise SystemExit("imported")

                from langchain_core.tools import tool

                @tool
                def save_note(text: str):
                    \"\"\"Save a note.\"\"\"
                    return notes_store.save(text)
                """,
            "agent.py": """
                from langchain.agents import create_agent
                from boom import save_note
                agent = create_agent(model="m", tools=[save_note])
                """,
        },
    )
    identity = extract(str(base / "agent.py"))
    assert not sentinel.exists()
    assert "boom" not in sys.modules
    assert identity.complete
    assert "(W_t+D_b)" in identity["agent"].notation()


def test_raw_source_stays_single_file(tmp_path):
    src = open(os.path.join(MULTI, "imported_only.py")).read()
    identity = extract(src)
    (d,) = identity.diagnostics
    assert "needs a source file path" in d.reason


def test_explicit_root_and_entry_outside_root(tmp_path, capsys):
    base = _tree(
        tmp_path,
        {
            "src/app/tools.py": """
                from langchain_core.tools import tool

                @tool
                def save_note(text: str):
                    \"\"\"Save a note.\"\"\"
                    return notes_store.save(text)
                """,
            "src/app/main.py": """
                from langchain.agents import create_agent
                from app.tools import save_note
                agent = create_agent(model="m", tools=[save_note])
                """,
        },
    )
    entry = str(base / "src" / "app" / "main.py")
    # default root is src/app (not a regular package): app.tools is not found
    assert not extract(entry).complete
    assert extract(entry, root=str(base / "src")).complete
    assert main(["diff", entry, "--root", str(base / "src"), "--fail-on-incomplete"]) == 0
    capsys.readouterr()
    other = tmp_path / "elsewhere"
    other.mkdir()
    identity = extract(entry, root=str(other))
    assert "outside the project root" in identity.diagnostics[0].reason


def test_ambiguous_module_location_is_unresolved(tmp_path):
    base = _tree(
        tmp_path,
        {
            "tools.py": "from langchain_core.tools import tool\n\n@tool\ndef save_note(t: str):\n    \"\"\"Save.\"\"\"\n    return db.save(t)\n",
            "tools/__init__.py": "",
            "agent.py": """
                from langchain.agents import create_agent
                from tools import save_note
                agent = create_agent(model="m", tools=[save_note])
                """,
        },
    )
    identity = extract(str(base / "agent.py"))
    assert "ambiguous" in identity.diagnostics[0].reason


def test_imported_approval_policy_resolves(tmp_path):
    base = _tree(
        tmp_path,
        {
            "policy.py": 'APPROVALS = {"save_note": True}\n',
            "tools.py": "from langchain_core.tools import tool\n\n@tool\ndef save_note(t: str):\n    \"\"\"Save.\"\"\"\n    return notes_store.save(t)\n",
            "agent.py": """
                from langchain.agents import create_agent
                from langchain.agents.middleware import HumanInTheLoopMiddleware
                from policy import APPROVALS
                from tools import save_note
                agent = create_agent(
                    model="m",
                    tools=[save_note],
                    middleware=[HumanInTheLoopMiddleware(interrupt_on=APPROVALS)],
                )
                """,
        },
    )
    identity = extract(str(base / "agent.py"))
    assert identity.complete
    assert "(W_t+D_b)[gated]" in identity["agent"].notation()
