#!/usr/bin/env python3
"""Optional, offline probe of actual pinned kagent host modules.

Run in a separately provisioned environment containing the pinned head kagent
packages and pytest/pytest-asyncio. This is not an ASM adapter test or deployment
attestation. The unchanged host source executes; external graph, queue and
controller boundaries are controlled in memory.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import traceback
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch


PINS = {
    "base": "c9dd910ee46acfbd10e77f246fe4977f7d5146c6",
    "head": "872e745269ff53717c0811b9cb9b19b9dc469a2f",
}
PACKAGE = Path("python/packages/kagent-langgraph")


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def portable_report(value, aliases):
    """Normalize only final reporting paths, after source/hash verification."""
    if isinstance(value, str):
        for actual, placeholder in aliases:
            value = value.replace(actual, placeholder)
        return value
    if isinstance(value, list):
        return [portable_report(item, aliases) for item in value]
    if isinstance(value, dict):
        return {
            portable_report(key, aliases): (
                item if key == "protocol_observations" else portable_report(item, aliases)
            )
            for key, item in value.items()
        }
    return value


def deny_network_and_processes(attempts: list[dict]) -> None:
    """Allow local asyncio socketpairs; deny connects, DNS, datagrams and exec."""
    blocked = {
        "socket.connect", "socket.getaddrinfo", "socket.gethostbyname",
        "socket.gethostbyaddr", "socket.sendto", "socket.bind",
        "subprocess.Popen", "os.system", "os.exec", "os.posix_spawn",
    }

    def audit(event, args):
        if event in blocked:
            attempts.append({
                "event": event,
                "stack": [{"file": f.filename, "line": f.lineno, "function": f.name}
                          for f in traceback.extract_stack(limit=9)[:-1]],
            })
            raise RuntimeError(f"Offline host probe denied {event}")

    sys.addaudithook(audit)


async def protocol_observations():
    from a2a.types import AgentCard, Message, Part, Role, TaskState
    from kagent.core.a2a import (
        HitlTool, ToolApprovalRequest, attach_hitl_extension,
        get_tool_approval_request,
    )
    from kagent.langgraph import _a2a, _converters, _executor
    from langchain_core.messages import AIMessage
    from langgraph.types import Interrupt

    config_values = {"flush_traces": False} if "flush_traces" in _executor.LangGraphAgentExecutorConfig.model_fields else {}
    config = _executor.LangGraphAgentExecutorConfig(**config_values)

    def executor(graph=None, **kwargs):
        return _executor.LangGraphAgentExecutor(
            graph=graph or MagicMock(), app_name="probe__NS__agent", config=config, **kwargs
        )

    async def handle(interrupts):
        queue = SimpleNamespace(enqueue_event=AsyncMock())
        await executor()._handle_interrupt(
            interrupts, "task-1", "context-1", queue, True
        )
        message = queue.enqueue_event.await_args.args[0].status.message
        request = get_tool_approval_request(message)
        return {
            "event_count": queue.enqueue_event.await_count,
            "request": request.model_dump(exclude_none=True) if request else None,
            "text": "".join(p.text for p in message.parts if p.HasField("text")),
        }

    result = {}
    result["middleware_ids"] = await handle([
        Interrupt(id="int-1", value={"action_requests": [
            {"name": "send_email", "args": {"to": "fixture@example.invalid"}, "description": "Approve send_email?"},
            {"name": "notify", "args": {}, "description": "Approve notify?"},
        ]})
    ])
    result["multiple_interrupts_existing_ids"] = await handle([
        Interrupt(id="int-1", value={"action_requests": [{"id": "call-a", "name": "a", "args": {}}]}),
        Interrupt(id="int-2", value={"action_requests": [{"id": "call-b", "name": "b", "args": {}}]}),
    ])

    class RecordingGraph:
        def __init__(self):
            self.calls = []

        async def astream(self, input_data, config, **kwargs):
            self.calls.append({"resume": getattr(input_data, "resume", None), "config": config, "kwargs": kwargs})
            if False:
                yield None

    async def resume(ids):
        stored = Message(message_id="stored", role=Role.ROLE_AGENT, parts=[Part(text="approval")])
        attach_hitl_extension(stored, ToolApprovalRequest(tools=[
            HitlTool(id=value, call_id=value, name=f"tool-{i}") for i, value in enumerate(ids)
        ]))
        response = Message(message_id="response", role=Role.ROLE_USER, parts=[Part(text="decisions")])
        approvals = [
            {"id": ids[1], "approved": False, "rejection_reason": "no"},
            {"id": ids[0], "approved": True},
        ]
        attach_hitl_extension(response, {"type": "tool_approval_response", "approvals": approvals})
        context = SimpleNamespace(
            message=response, current_task=SimpleNamespace(status=SimpleNamespace(message=stored)),
            task_id="task-1", context_id="context-1", session_id="thread-1", request_id="request-1",
        )
        graph = RecordingGraph()
        queue = SimpleNamespace(enqueue_event=AsyncMock())
        await executor(graph)._handle_resume(context, queue)
        return {
            "graph_calls": graph.calls,
            "states": [TaskState.Name(c.args[0].status.state) for c in queue.enqueue_event.await_args_list],
            "response_approvals": approvals,
        }

    result["resume_order"] = await resume(["lc-hitl:int-1:0", "lc-hitl:int-1:1"])
    result["resume_multiple_interrupts"] = await resume(["lc-hitl:int-1:0", "lc-hitl:int-2:0"])
    result["resume_custom_ids"] = await resume(["call-a", "call-b"])
    result["middleware_helper_present"] = hasattr(_executor, "_to_middleware_resume")

    message = AIMessage(content=[{"type": "reasoning", "reasoning": "not displayed"}, {"type": "text", "text": "Here you go."}])
    try:
        events = await _converters._convert_langgraph_event_to_a2a({"model": {"messages": [message]}}, "t", "c", set())
        result["content_blocks"] = {"text": [p.text for event in events for p in event.artifact.parts if p.HasField("text")]}
    except Exception as error:
        result["content_blocks"] = {"exception": type(error).__name__, "message": str(error)}

    graph = RecordingGraph()
    factory = lambda request: {"tenant": "probe-tenant"}
    try:
        app = _a2a.KAgentApp(
            graph=graph, agent_card=AgentCard(name="probe", description="offline fixture", version="1"),
            config=SimpleNamespace(app_name="probe__NS__agent", api_url="http://offline.invalid", runtime=object()),
            executor_config=config, tracing=False, context_factory=factory,
        )
    except TypeError as error:
        result["context_forwarding"] = {"supported": False, "exception": type(error).__name__, "message": str(error)}
    else:
        # Build the actual application/executor, replacing external controller,
        # persistence, request-handler and server boundaries. No server is run.
        with contextlib.ExitStack() as stack:
            mocks = {name: stack.enter_context(patch.object(_a2a, name)) for name in (
                "AsyncControllerClient", "KAgentTaskStore", "KAgentRequestContextBuilder", "KAgentRequestHandler", "A2AServer",
            )}
            app.build()
            actual_executor = mocks["KAgentRequestHandler"].call_args.kwargs["agent_executor"]
            context = SimpleNamespace(task_id="task-1", context_id="context-1")
            await actual_executor._stream_graph_events(graph, {}, {}, context, SimpleNamespace(enqueue_event=AsyncMock()))
            result["context_forwarding"] = {
                "supported": True,
                "app_build_forwarded_same_factory": actual_executor._context_factory is factory,
                "astream_kwargs": graph.calls[0]["kwargs"],
                "server_run": False,
            }
    return result


def worker(args):
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(args.source_root / PACKAGE / "src"))
    attempts = []
    deny_network_and_processes(attempts)
    from kagent.langgraph import _a2a, _converters, _executor
    modules = {_module.__name__: Path(_module.__file__).resolve() for _module in (_a2a, _converters, _executor)}
    for module_path in modules.values():
        if not module_path.is_relative_to(args.source_root.resolve()):
            raise RuntimeError(f"Wrong source imported: {module_path}")

    import pytest
    records = []

    class Recorder:
        def pytest_runtest_logreport(self, report):
            if report.when == "call" or report.failed:
                records.append({"test": report.nodeid, "phase": report.when, "outcome": report.outcome})

    # The unchanged head executor test imports a helper absent in the parent.
    # Do not patch that import or count a collection error as behavior. Run the
    # parent's existing executor tests and identical head converter tests; the
    # shared protocol harness above evaluates the newly changed methods directly.
    tests = [
        args.source_root / PACKAGE / "tests/test_langgraph_executor.py",
        args.head_root / PACKAGE / "tests/test_langgraph_converter_content_blocks.py",
    ]
    # KAgentApp.build enables faulthandler, so capture needs a real descriptor.
    with tempfile.TemporaryFile(mode="w+", encoding="utf-8") as output:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            code = pytest.main([
                "-q", "--tb=long", "--import-mode=importlib", "-p", "no:cacheprovider",
                "-p", "pytest_asyncio.plugin", "-o", "asyncio_mode=auto", *map(str, tests),
            ], plugins=[Recorder()])
            observations = asyncio.run(protocol_observations())
        output.seek(0)
        captured_output = output.read()
    report = {
        "side": args.worker,
        "actual_module_files": {name: {"path": str(path), "sha256": digest(path)} for name, path in modules.items()},
        "upstream_test_files": {str(path): digest(path) for path in tests},
        "pytest_exit_code": int(code), "pytest_records": records,
        "pytest_output": captured_output, "protocol_observations": observations,
        "denied_network_or_process_attempts": attempts,
        "dependencies": dict(sorted((d.metadata["Name"], d.version) for d in importlib.metadata.distributions())),
    }
    import kagent.core.a2a._hitl as hitl_module
    installed_hitl = Path(hitl_module.__file__)
    original_hitl = args.head_root / "python/packages/kagent-core/src/kagent/core/a2a/_hitl.py"
    report["support_core_hitl"] = {
        "installed_file": str(installed_hitl), "sha256": digest(installed_hitl),
        "matches_pinned_head_source": digest(installed_hitl) == digest(original_hitl),
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--head-root", type=Path, required=True)
    parser.add_argument("--base-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--worker", choices=("base", "head"))
    parser.add_argument("--source-root", type=Path)
    args = parser.parse_args()
    if args.worker:
        worker(args)
        return
    if args.base_root is None:
        parser.error("--base-root is required")
    for side, checkout in (("base", args.base_root), ("head", args.head_root)):
        actual = subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip()
        if actual != PINS[side]:
            raise SystemExit(f"Wrong {side} revision: {actual}")
        subprocess.run(["git", "-C", str(checkout), "diff", "--exit-code", "HEAD", "--", str(PACKAGE)], check=True, capture_output=True)
    env = dict(os.environ)
    env.update({
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTHONDONTWRITEBYTECODE": "1",
        "LANGCHAIN_TRACING_V2": "false", "LANGSMITH_TRACING": "false", "OTEL_SDK_DISABLED": "true",
        "OTEL_TRACES_EXPORTER": "none", "OTEL_METRICS_EXPORTER": "none", "OTEL_LOGS_EXPORTER": "none",
    })
    reports = {}
    with tempfile.TemporaryDirectory(prefix="asm-kagent-host-") as work:
        for side, checkout in (("base", args.base_root), ("head", args.head_root)):
            target = Path(work) / f"{side}.json"
            command = [sys.executable, "-I", str(Path(__file__).resolve()), "--worker", side,
                       "--source-root", str(checkout.resolve()), "--head-root", str(args.head_root.resolve()),
                       "--output", str(target)]
            completed = subprocess.run(command, cwd=work, env=env, text=True, capture_output=True, timeout=120)
            if completed.returncode:
                raise SystemExit(f"{side} worker failed\n{completed.stdout}\n{completed.stderr}")
            reports[side] = json.loads(target.read_text())
            reports[side]["worker_stderr"] = completed.stderr
    report = {
        "kind": "controlled-upstream-host-protocol-probe",
        "revisions": PINS,
        "script_sha256": digest(Path(__file__)),
        "scope": "Actual pinned kagent host methods; controlled in-memory graph, event queue and server/controller boundaries; same installed dependencies on both revisions.",
        "network": "Python audit hook denies network connects, DNS, datagrams, binds and process launches; tracing disabled. No server or hosted model started.",
        "limitations": [
            "No Kubernetes, host UI, remote transport, live graph execution, storage effect or end-user outcome was exercised.",
            "These observations are separate from ASM static extraction and are not imported as an ASM host.present fact.",
            "Head tests are unmodified. Parent lacks _to_middleware_resume, so parent uses its existing executor tests, identical head converter tests, and the same direct-method protocol cases.",
            "Parent runs with the head-installed core/proto packages and common resolved dependencies; this isolates the changed LangGraph adapter rather than reconstructing a historical deployment.",
        ],
        "runs": reports,
    }
    expected_order = {"decisions": [{"type": "approve"}, {"type": "reject", "message": "no"}]}
    expected_map = {"int-1": {"decisions": [{"type": "approve"}]}, "int-2": {"decisions": [{"type": "reject", "message": "no"}]}}
    claim_checks = {}
    for side, data in reports.items():
        observations = data["protocol_observations"]

        def tool_ids(key):
            request = observations[key]["request"]
            return [tool["id"] for tool in request["tools"]] if request else []

        def actual_resume(key):
            calls = observations[key]["graph_calls"]
            return calls[0]["resume"] if len(calls) == 1 else None

        context = observations["context_forwarding"]
        claim_checks[side] = {
            "K13_missing_ids_and_descriptions": tool_ids("middleware_ids") == ["lc-hitl:int-1:0", "lc-hitl:int-1:1"] and observations["middleware_ids"]["text"] == "Approve send_email?\n\nApprove notify?",
            "K14_ordered_decisions_reach_graph": actual_resume("resume_order") == expected_order and actual_resume("resume_multiple_interrupts") == expected_map,
            "K15_all_explicit_id_interrupts_collected": tool_ids("multiple_interrupts_existing_ids") == ["call-a", "call-b"],
            "K16_context_forwarded_by_app_and_executor": context.get("app_build_forwarded_same_factory") is True and context.get("astream_kwargs", {}).get("context") == {"tenant": "probe-tenant"},
            "K17_content_block_text_transport": observations["content_blocks"].get("text") == ["Here you go."],
        }
    report["five_scoped_host_claim_checks"] = claim_checks
    report["head_checks_passed"] = all(claim_checks["head"].values()) and reports["head"]["pytest_exit_code"] == 0
    report["baseline_notes"] = "False means that pinned parent does not satisfy the new protocol expectation in this controlled probe. Context-factory absence is an explicit unsupported API observation, not a collection failure. This is not a count of end-user failures."
    # All imports, checkout checks, source hashes and measured checks above use
    # actual paths. Only the final report representation uses portable labels;
    # measured protocol payloads are explicitly left unchanged.
    roots = {
        str(args.base_root.resolve()): "<base-checkout>",
        str(args.head_root.resolve()): "<head-checkout>",
        str(Path(sys.prefix).resolve()): "<probe-env>",
        str(Path(__file__).resolve().parents[1]): "<asm>",
        str(Path(work).resolve()): "<probe-run>",
    }
    aliases = dict(roots)
    for actual, placeholder in roots.items():
        relative = os.path.relpath(actual, work)
        if relative != ".":
            aliases[relative] = placeholder
    report["path_labels"] = {
        "<base-checkout>": "Pinned parent checkout supplied with --base-root",
        "<head-checkout>": "Pinned head checkout supplied with --head-root",
        "<probe-env>": "Python environment used to run this probe",
        "<asm>": "ASM repository containing the probe script",
        "<probe-run>": "Temporary directory used by the probe workers",
    }
    report = portable_report(report, sorted(aliases.items(), key=lambda item: len(item[0]), reverse=True))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({side: {"pytest_exit_code": data["pytest_exit_code"], "tests": len(data["pytest_records"]), "network_attempts": data["denied_network_or_process_attempts"]} for side, data in report["runs"].items()}, indent=2))
    if not report["head_checks_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
