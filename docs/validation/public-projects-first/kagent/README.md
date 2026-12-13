# kagent: first actual-source candidate retest

ASM **0.3.0rc1** recognizes the native graph partially. It recovers **7 of 17 frozen source claims**, with **0 incorrect and 10 unknown**. Within the eight graph/construction/route claims it recovers seven. It does **not detect the five actual host changes**. All three base/head comparisons return **UNKNOWN (exit 3)**. Successful snapshot emission (exit 0) is not an application validation pass.

This archive is the first run on the original public project, before any subsequent improvements prompted by it. Do not replace these artifacts with later results. No upstream source was rewritten, imported, or executed. Both worktrees remained clean.

## Source and selection

Repository: [kagent-dev/kagent](https://github.com/kagent-dev/kagent). Base `c9dd910ee46acfbd10e77f246fe4977f7d5146c6` is the first parent of head `872e745269ff53717c0811b9cb9b19b9dc469a2f` ([host change](https://github.com/kagent-dev/kagent/commit/872e745269ff53717c0811b9cb9b19b9dc469a2f)). The four original source hashes match the archived published-0.2.0 baseline. `expected.json` freezes exact hashes and seventeen manual source claims before this candidate run.

The actual package script is `hitl_tools.cli:main`, which imports `graph` from `agent.py` and supplies it to `KAgentApp`. We selected the underlying graph as `python/samples/langgraph/hitl-tools/hitl_tools/agent.py:graph`. Separate CLI and host diagnostic configurations show their unsupported status; those configurations are not claims that arbitrary host classes are agent roots. See [graph source](https://github.com/kagent-dev/kagent/blob/872e745269ff53717c0811b9cb9b19b9dc469a2f/python/samples/langgraph/hitl-tools/hitl_tools/agent.py), [deployment CLI](https://github.com/kagent-dev/kagent/blob/872e745269ff53717c0811b9cb9b19b9dc469a2f/python/samples/langgraph/hitl-tools/hitl_tools/cli.py), and [package script](https://github.com/kagent-dev/kagent/blob/872e745269ff53717c0811b9cb9b19b9dc469a2f/python/samples/langgraph/hitl-tools/pyproject.toml).

## Measured result

| Scope | Recovered | Unknown | Meaning |
|---|---:|---:|---|
| Native graph construction, named nodes, routes | 7 / 8 | 1 | START → agent, tools → agent, and conditional agent → tools are recovered; conditional END-key mapping is unresolved. |
| Model-bound tools | 0 / 2 | 2 | Neither get_time nor delete_file is recovered as a tool. |
| Custom approval control flow | 0 / 1 | 1 | run_tools is opaque; no approval relationship is emitted. |
| Mock-effect source body | 0 / 1 | 1 | No effect fact is emitted. The upstream tool only returns text and does not delete a file. |
| Actual host patch claims | 0 / 5 | 5 | Host components are unsupported and no host observations were supplied. |

The graph has two named nodes (`agent`, `tools`) plus START/END boundaries. The root formula is `E_s-W_s`; opaque node formulas are `E_s`. The formula is a projection of partial knowledge. No `requires_approval` edge, tool registration, effect fact, or runtime fact is emitted. Merely calling a graph node `tools` does not establish tool registration.

The sample graph is **byte-identical** across this host patch. Its equal partial semantic fingerprint is therefore unsurprising. The repository source digest changes because the host sources change, but this is provenance, not detection of their semantics. The recovered graph does not include host execution or resume conversion. Configuring `host.id = kagent` adds identity and an explicit `NO_HOST_EVIDENCE` gap; it does not enable a kagent host adapter.

| Compared configuration | Status | Exit | Known drift | Principal gaps |
|---|---|---:|---|---|
| Underlying native graph | unknown | 3 | false | GRAPH_NODE_BODY_NOT_MODELED, ROUTE_DECISION_BODY_NOT_MODELED, UNRESOLVED_CONDITIONAL_ROUTE, PARTIAL_GRAPH_ROUTES |
| Actual deployment CLI | unknown | 3 | false | UNSUPPORTED_COMPONENT |
| Three changed host components | unknown | 3 | false | UNSUPPORTED_COMPONENT |

All configurations additionally report `NO_HOST_EVIDENCE` and unresolved installed framework versions. No policy was requested; `policy_status` is `not_requested`. The `drifted: false` field only says no known modeled drift was found. It does not certify the public patch.

## Frozen claims and scoring

K01–K07 are scored from typed graph nodes/edges and their source evidence. K02 uses selected compiled-symbol resolution and the explicit compile source evidence at line175; it does not claim compile execution. K03/K04 use named node evidence at the referenced function definition and registration. A diagnostic mentioning a construct is not scored as recovery of the missing relationship.

| ID | Frozen source claim | Result | Basis |
|---|---|---|---|
| K01 | Selected source constructs native LangGraph StateGraph | correct | Native graph node has constructor StateGraph; source evidence at agent.py:167. |
| K02 | Selected graph symbol compiles that builder | correct | Selected graph is resolved through compile, with source evidence at agent.py:175. This is static construction evidence, not proof compile was executed. |
| K03 | Registers named agent node with call_model | correct | Named agent node and contains edge recovered; node evidence points to call_model at line76 and registration evidence to line168. Function body remains opaque. |
| K04 | Registers named tools node with run_tools | correct | Named tools node and contains edge recovered; node evidence points to run_tools at line82 and registration evidence to line169. Function body remains opaque. |
| K05 | Fixed START to agent route | correct | routes_to edge from __start__ to named agent recovered. |
| K06 | Fixed tools to agent route | correct | routes_to edge from named tools to named agent recovered. |
| K07 | Conditional agent to tools route under tools label | correct | routes_to edge from named agent to named tools recovered with condition tools and routing conditional. |
| K08 | Conditional agent to END route under END label | unknown | No agent-to-__end__ edge. END is a named sentinel used as map key; UNRESOLVED_CONDITIONAL_ROUTE and PARTIAL_GRAPH_ROUTES reported. |
| K09 | Model binding includes get_time via ALL_TOOLS | unknown | No tool node or model binding recovered. call_model body is GRAPH_NODE_BODY_NOT_MODELED; llm.bind_tools is not connected to selected graph. |
| K10 | Model binding includes delete_file via ALL_TOOLS | unknown | No tool node or model binding recovered. call_model body is GRAPH_NODE_BODY_NOT_MODELED; llm.bind_tools is not connected to selected graph. |
| K11 | Custom run_tools checks delete_file approval membership and correlated decision before invocation | unknown | No requires_approval relation or approval fact. Custom run_tools body is GRAPH_NODE_BODY_NOT_MODELED. Manual source approval control flow is not a runtime observation. |
| K12 | delete_file body is a mock response with no filesystem deletion statement | unknown | No effect fact. delete_file is not registered in recovered graph. Its mock returned text cannot establish a real deletion outcome. |
| K13 | Host synthesizes missing middleware correlation IDs | unknown | Host executor is UNSUPPORTED_COMPONENT; NO_HOST_EVIDENCE. Changed source hashes are provenance, not synthesized-ID behavior detection. |
| K14 | Host converts middleware approvals to ordered decisions and calls conversion on resume | unknown | Host executor is UNSUPPORTED_COMPONENT; NO_HOST_EVIDENCE. Approval-to-resume translation is not modeled. |
| K15 | Host collects all pending interrupts rather than only first | unknown | Host executor is UNSUPPORTED_COMPONENT; NO_HOST_EVIDENCE. Multi-interrupt handling is not modeled. |
| K16 | KAgentApp forwards context_factory to executor and executor passes context to astream | unknown | KAgentApp and executor are UNSUPPORTED_COMPONENT; NO_HOST_EVIDENCE. Context forwarding is not modeled. |
| K17 | Converter forwards text from content block messages | unknown | Converter is UNSUPPORTED_COMPONENT; NO_HOST_EVIDENCE. Content block extraction is not modeled. |

The host labels describe a manual source diff, not successful host runtime behavior. No real application outcome is attested. There were no observed failing requirements in this static run, so a runtime false-pass rate cannot be measured.

## Exact reproduction

Local paths below are normalized descriptive placeholders. They preserve the recorded command structure and should be replaced before manual execution. Source hashes, analyzer hashes, measured outputs and claim scores are unchanged. The standalone public-project runner also reproduces this selection.

Use an isolated environment with the same candidate wheel installed. This run used `<installed-env>/bin/python`, importing ASM from site-packages, and adapter `langchain-family/0.3.0rc1`. The tested source adapter SHA-256 is `ca031c00d33998912acab9e56905c37ffbd285c457cf0fa544279eeac21aa640`. Package version alone is insufficient to distinguish later unreleased builds.

```bash
git clone https://github.com/kagent-dev/kagent.git <head-checkout>
git -C <head-checkout> checkout --detach 872e745269ff53717c0811b9cb9b19b9dc469a2f
git -C <head-checkout> worktree add --detach <base-checkout> c9dd910ee46acfbd10e77f246fe4977f7d5146c6
```

Copy the three archived `*-config.json` files to `<reports>/`. The complete exact argument arrays, cwd, output filenames and exit codes for all nine commands are in `result.json`. For example:

```bash
<installed-env>/bin/python -I -m asm.cli snapshot --root <base-checkout> --config <reports>/graph-config.json --revision c9dd910ee46acfbd10e77f246fe4977f7d5146c6 > <reports>/graph-base-snapshot.json
<installed-env>/bin/python -I -m asm.cli snapshot --root <head-checkout> --config <reports>/graph-config.json --revision 872e745269ff53717c0811b9cb9b19b9dc469a2f > <reports>/graph-head-snapshot.json
<installed-env>/bin/python -I -m asm.cli compare <reports>/graph-base-snapshot.json <reports>/graph-head-snapshot.json --fail-on-drift --format json > <reports>/graph-comparison.json
```

Run from `<execution-directory>` to avoid working-tree module shadowing. Repeat the same commands with `host` and `cli`. Comparison exit3 is expected for this archived candidate. No dependency installation or target import is required.

## Improvement candidates and boundary

A bounded END-sentinel conditional map key and explicit local `bind_tools(ALL_TOOLS)` with literal decorated function references are useful next adapter targets. The latter must be connected to the selected node's actual model invocation, not collected by name from unrelated module code. These are prospective improvements, not counted in this run.

The custom approval loop combines membership, interrupt, decision type, matching call ID, rejection handling and invocation. Host conversion handles separately synthesized IDs and ordered resume decisions. Those semantics require dedicated support or correctly scoped observed evidence. A host-name switch or a recognizer for this patch would not establish general host correctness.
