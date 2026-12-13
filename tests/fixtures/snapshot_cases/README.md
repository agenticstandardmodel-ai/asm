# Snapshot acceptance fixtures

`expected.json` is the hand-written oracle for the named F00-F05 controls. It was
written before running the new adapter. F01, F02 and F04 are single changes to
`healthy/`; the acceptance runner creates them in temporary directories. F03
changes only the hashed host configuration, so the agent graph must stay
unchanged while the build digest changes. F05 changes only evidence.

The source fixture uses LangChain's public `create_agent`, `@tool`, and literal
`HumanInTheLoopMiddleware` shapes. Ordinary pytest tests need no frameworks.
The installed-wheel acceptance runner separately executes this exact source
with a genuine LangChain graph and a scripted local model. Each approve/reject
trial starts a fresh subprocess. The local host checks the pending action and
returns its corresponding decision; independent reads of `storage.records`
establish the before/after result. This is the configured in-memory application
record target, not a durable database. The runtime rejects network access and
requires the version pins below. Model and tool response text is deliberately
the same in the healthy and removed-write variants and is never an outcome
oracle.

`host_fixture.py` also contains a small JSON-sink stand-in for fast unit tests of
the harness itself. The acceptance runner uses its separate real-source path.
Neither path is an upstream kagent replay or proof of deployed behavior.

`sources.json` pins source SHA-256 values. The real-source acceptance runtime is
LangChain **1.6.0**, LangGraph **1.3.3**, langchain-core **1.9.4**, and
langgraph-checkpoint **4.3.2**. Only this exact combination is tested here.

Run the installed-wheel acceptance from outside the source checkout:

```bash
python /path/to/asm/tests/run_snapshot_acceptance.py --runtime-python /path/to/framework-venv/bin/python
```

The interpreter running the script must have the ASM wheel installed. The
optional runtime interpreter needs the pinned framework packages (see
`tests/framework-pilot-requirements.txt`). The runner refuses to use an ASM
import from the repository and needs no API key, hosted model, live service,
database, or remote write. Full-suite pytest also checks malformed, stale,
conflicting and over-claiming evidence inputs.
