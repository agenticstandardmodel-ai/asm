# Controlled observation of the upstream kagent host patch

The pinned head passes **15 of 15 unchanged upstream tests** in the two requested
test files. Five additional comparisons of actual parent/head methods confirm the
five scoped host changes identified during static review. These are host protocol
observations with controlled inputs and external boundaries. ASM's static host
analysis remains unknown.

The tested revisions are:

- Parent: `c9dd910ee46acfbd10e77f246fe4977f7d5146c6`.
- Head: `872e745269ff53717c0811b9cb9b19b9dc469a2f`.

## Observed differences

| Claim | Parent behavior under the shared probe | Head behavior under the shared probe |
|---|---|---|
| K13: middleware correlation IDs | ID-less actions produce no approval extension; the event contains generic human-input text. | The request contains `lc-hitl:int-1:0` and `lc-hitl:int-1:1`, with the supplied descriptions in the hint. |
| K14: ordered resume decisions | Actual `_handle_resume` passes the original approval response into `Command.resume`. | The graph boundary receives ordered approve/reject decisions. Multiple interrupts produce a map keyed by interrupt ID. |
| K15: every pending interrupt | Two interrupts with existing IDs produce only the first tool request. | Both `call-a` and `call-b` are presented. Using existing IDs isolates this change from ID synthesis. |
| K16: context forwarding | The actual application constructor rejects `context_factory` as unsupported. | `KAgentApp.build` passes the same factory into its actual executor; its actual streaming method passes the resulting context to the graph boundary. |
| K17: content-block text | A reasoning-plus-text message produces no text artifact. | The text artifact contains `Here you go.`; reasoning content is excluded. |

For custom graph-supplied IDs, both revisions preserve the original approval
payload. The probe also records the resumed call's thread ID in the actual graph
invocation config. The graph is an in-memory recorder;
the reported `TASK_STATE_COMPLETED` is the host's response to that controlled
empty stream and does not establish a successful tool or application outcome.

## Upstream tests

The head executes the unchanged `test_langgraph_executor.py` and
`test_langgraph_converter_content_blocks.py`: **15 passed**.

The parent executes its existing eight executor tests and the **same head
converter test file**: **9 passed, 1 failed**. The failure is the expected missing
content-block text, with the complete assertion output preserved in the JSON
report. The head executor tests import `_to_middleware_resume`, which does not
exist in the parent. We did not patch this import or count a collection failure
as a behavioral result. The shared protocol probe calls the actual parent and
head interrupt/resume methods to compare the changed behavior directly.

## Isolation and limits

Each revision runs in a fresh interpreter. The runner explicitly selects its
unchanged `kagent-langgraph/src` directory and verifies that the actual imported
host files come from that checkout. It records their source hashes. Both runs use
the same installed head core/proto packages and resolved dependencies, isolating
the changed LangGraph adapter rather than reconstructing a historical deployment.
The installed core HITL helper's hash matches the pinned head source.

The methods, message types, validation functions, converter, application builder,
and executor are real upstream code. The graph, event queue, controller,
persistence, request-handler and server boundaries are controlled in memory.
No server, hosted model, Kubernetes deployment, host UI, storage action or real
agent application is started. We do not import this result as an ASM
`host.present` assertion or claim the whole application works.

A Python audit hook denies network connects, DNS, datagrams, binds and process
launches in each worker, and tracing is disabled. Each import sequence attempts
one local bind in urllib3's `_has_ipv6` capability probe; both attempts are denied
and their stacks are recorded. There are no audited connect or DNS attempts.
This is a controlled Python test boundary, not a claim of operating-system
network isolation.

## Reproduction and artifacts

Provision a separate environment with the pinned head's local `kagent-proto`,
`kagent-core` and `kagent-langgraph` packages, pytest and pytest-asyncio. The report
contains all resolved package versions; `kagent-host-probe-dependencies.txt`
provides the same version inventory. The package versions of the local kagent
components alone do not identify their source revision.

From the ASM repository, set these three paths to your isolated probe environment
and the two pinned checkouts:

```bash
ASM_PROBE_PYTHON=/path/to/probe-env/bin/python
ASM_KAGENT_BASE=/path/to/kagent-parent-checkout
ASM_KAGENT_HEAD=/path/to/kagent-head-checkout
"$ASM_PROBE_PYTHON" tests/run_kagent_host_probe.py \
  --base-root "$ASM_KAGENT_BASE" \
  --head-root "$ASM_KAGENT_HEAD" \
  --output docs/validation/public-projects-final/kagent-host-probe.json
```

The runner checks both Git revisions and rejects tracked modifications under the
target LangGraph package. It records source/test/script hashes, module paths,
full test output, protocol payloads, dependency versions and five exact scoped
checks. The command exits unsuccessfully if the head tests or these five checks
fail. Parent failures and unsupported APIs remain explicit counterfactual
observations, not failures to collect tests.

After completing source-path verification, hash checks and measurements, the
runner replaces machine-specific reporting paths with `<base-checkout>`,
`<head-checkout>`, `<probe-env>`, `<asm>` and `<probe-run>`. These labels appear in
module locations, test output and audit stacks. Measured protocol payloads and
claim results remain unchanged.
