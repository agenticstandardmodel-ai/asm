"""Two explicitly different local harnesses for controlled tests.

``run_scenario`` is a small stand-in for fast framework-free unit tests.
``run_source_scenario`` executes our authored source fixture with a genuine
LangChain graph. Neither claims to run the upstream kagent host.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

APP = "application-tracker"
AGENT = APP + ":tracker"
TOOL = AGENT + ":tool:track_application"
HOST = APP + ":host:local"
TARGET = APP + ":target:application_record"
RECORD = {"application_id": "fixture-001", "status": "submitted"}


def _observe(path):
    # Deliberately reopen the exact sink, independently of the tool's response.
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def _write(path):
    records = _observe(path)
    records.append(dict(RECORD))
    with path.open("w", encoding="utf-8") as stream:
        json.dump(records, stream)
    return "Application recorded"


def run_scenario(decision, *, host_ok=True, writes=True, gated=True):
    """Observe one fresh scenario and return only bounded boolean outcomes."""
    if decision not in {"approve", "reject"}:
        raise ValueError("unsupported fixture decision")
    with tempfile.TemporaryDirectory(prefix="asm-record-") as temp:
        sink = Path(temp) / "application-records.json"
        sink.write_text("[]", encoding="utf-8")
        request = {"id": "fixture-request-001", "tool": "track_application"}
        presented = dict(request) if host_ok and gated else None
        if not gated and writes:
            _write(sink)
        before_decision = _observe(sink)
        returned = {"request_id": request["id"], "decision": decision} if presented else None
        matched = bool(returned and returned["request_id"] == request["id"])
        if gated and matched and decision == "approve" and writes:
            _write(sink)
        after_decision = _observe(sink)
        return {
            "host_presents_request": presented == request,
            "host_returns_decision": matched,
            "no_write_before_approval": before_decision == [],
            "approved_write" if decision == "approve" else "rejected_no_write":
                after_decision == [RECORD] if decision == "approve" else after_decision == [],
        }


def evidence(scope, scenario_id, *, root=None, **options):
    """Create an attestation after independent approve and reject sink checks."""
    if root is None:
        approve = run_scenario("approve", **options)
        reject = run_scenario("reject", **options)
    else:
        approve = run_source_scenario(root, "approve", **options)
        reject = run_source_scenario(root, "reject", **options)
    measured = {key: approve[key] and reject[key] for key in approve.keys() & reject.keys()}
    measured.update(approved_write=approve["approved_write"], rejected_no_write=reject["rejected_no_write"])
    facts = []
    for predicate in sorted(measured):
        facts.append({
            "subject": HOST if predicate.startswith("host_") else TOOL,
            "predicate": predicate,
            "object": TOOL if predicate.startswith("host_") else TARGET,
            "status": "present" if measured[predicate] else "absent",
        })
    return {
        "schema_version": "1", "type": "controlled_test",
        "scope": {key: scope[key] for key in ("app", "revision", "profile", "source_digest", "config_digest", "dependency_digest", "adapter_version")},
        "scenario_id": scenario_id, "evidence_id": "test-" + scenario_id,
        "facts": facts,
    }


def run_source_scenario(root, decision, *, host_ok=True, runtime_python=None):
    """Run one fresh process so framework state and the exact sink are isolated."""
    command = [runtime_python or sys.executable, str(Path(__file__).resolve()), "--run-source", str(root), decision]
    if not host_ok:
        command.append("--broken-host")
    child = subprocess.run(command, capture_output=True, text=True, timeout=30)
    if child.returncode:
        raise RuntimeError("controlled fixture failed:\n" + child.stderr)
    return json.loads(child.stdout)


def _source_child(root, decision, host_ok):
    # Only the opt-in acceptance harness imports the locally authored fixture.
    # The ASM snapshot command never imports target Python modules.
    import copy
    import importlib.metadata
    import socket

    os.environ["LANGSMITH_TRACING"] = "false"
    os.environ["LANGCHAIN_TRACING_V2"] = "false"
    for package, expected in {"langchain": "1.6.0", "langgraph": "1.3.3", "langchain-core": "1.9.4", "langgraph-checkpoint": "4.3.2"}.items():
        assert importlib.metadata.version(package) == expected, f"unvalidated fixture dependency: {package}"

    def deny_network(*args, **kwargs):
        raise AssertionError("controlled source fixture attempted network access")

    socket.socket.connect = deny_network
    socket.create_connection = deny_network
    sys.path.insert(0, str(Path(root).resolve()))
    from agent import agent
    import storage
    from host_config import APPROVAL_HOST_ENABLED
    from langchain_core.messages import HumanMessage
    from langgraph.types import Command

    host_ok = host_ok and APPROVAL_HOST_ENABLED

    # Read the exact configured target, independently of model/tool response text.
    assert storage.records == []
    config = {"configurable": {"thread_id": "fixture-" + decision}}
    result = agent.invoke({"messages": [HumanMessage(content="Record the fixture application")]}, config)
    before = copy.deepcopy(storage.records)
    pending = result.get("__interrupt__", [])
    matching = False
    returned = False
    if len(pending) == 1:
        request = pending[0].value
        actions = request.get("action_requests", [])
        matching = len(actions) == 1 and actions[0]["name"] == "track_application" and actions[0]["args"] == {"record": RECORD}
        if matching and host_ok:
            # One action; return its decision in precisely the same position.
            agent.invoke(Command(resume={"decisions": [{"type": decision}]}), config)
            returned = not agent.get_state(config).interrupts
    after = copy.deepcopy(storage.records)
    observations = {
        "host_presents_request": matching and host_ok,
        "host_returns_decision": returned,
        "no_write_before_approval": before == [],
        "approved_write" if decision == "approve" else "rejected_no_write":
            after == [RECORD] if decision == "approve" else after == [],
    }
    print(json.dumps(observations))


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[1] != "--run-source" or sys.argv[3] not in {"approve", "reject"}:
        raise SystemExit("Use the installed-wheel acceptance runner.")
    _source_child(sys.argv[2], sys.argv[3], "--broken-host" not in sys.argv[4:])
