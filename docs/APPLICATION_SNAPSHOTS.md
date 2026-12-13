# Application snapshots and revision comparison

The 0.3 release candidate adds a configured application graph, evidence-scoped
facts, and cross-revision comparison. These commands are separate from the
existing `asm extract` and `asm diff`. The old commands retain their 0.2 behavior.

The initial product question is concrete: **Did the application keep its approval
rule, can the host return the matching decision, and did the intended record get
written?** Those are independent checks. A configured gate alone cannot answer
the other two.

## Try the release candidate without a model key

From this source checkout, install the candidate and run the complete local demo:

```bash
python -m pip install .
python examples/snapshot_demo.py
```

The demo copies a small application into two temporary trees and removes just
the record-write operation. The public tool and approval rule remain. It checks
that the formulas remain identical while the typed `may_write` relationship is
removed. Its report contains a passing approval configuration, a failing required
record operation, and an unknown host interaction. The program exits successfully
only if all three expected distinctions hold. It does not run the fixture agent,
install LangChain, contact a model, or write to an external service.

To save the inspectable output:

```bash
python examples/snapshot_demo.py --output demo-results
```

The demo files are available in the repository/sdist, not inside the installed
wheel. The `asm` CLI and `asm.snapshot` Python API are installed by the wheel.

## Select the application explicitly

Place this `asm.toml` beside a project, or pass its explicit path:

```toml
schema_version = "1"

[application]
id = "application-tracker"
profile = "test"

[application.entrypoints]
tracker = "agent.py:agent"

[targets.application_record]
symbol = "storage.py:records"
kind = "application_record"

[host]
id = "local"
```

`tracker` is a stable component ID. `agent.py:agent` is its current source
location. Moving that file or re-exporting its symbol can change the location
without changing structural identity. An entry is a module-level constructor,
compiled graph, supported re-export, or supported simple factory. ASM starts at
these selected symbols, not the first constructor found in a file. A decoy or
unrelated agent elsewhere in the project is not the application.

Each target is a logical application-record sink, explicitly associated with a
Python variable. ASM recognizes a narrow set of operations on that exact
resolved receiver. It does not infer the host filesystem, all database writes,
or arbitrary effects from names. A source `may_write` fact means the operation
appears in supported source; it does not establish that a record was committed.

The host entry declares a logical identity only. It never claims the host is
running, has shown an approval request, or has returned a decision.

## Produce and compare snapshots

```bash
asm snapshot --root base-worktree --config base-worktree/asm.toml > base.json
asm snapshot --root head-worktree --config head-worktree/asm.toml > head.json
asm compare base.json head.json --format json > comparison.json
```

Snapshot output defaults to JSON. `--format text` provides a short summary.
`--revision COMMIT` attaches a caller-supplied revision label; the analyzer always
records its own source digest, so a label is not treated as verified Git state.
Without a label, the revision is `sha256:<source_digest>`.

The source digest covers the Python source tree, excluding `.git`, environment,
cache and build directories. It is checked before and after extraction. It is
not a digest of a container image, deployment, JavaScript host, or external
service. Configuration and dependency manifests have separate digests. Resolved
framework versions remain unknown unless established outside static analysis.

Both snapshots must use the same schema, adapter revision, application ID,
profile, and set of stable entry IDs. Source/configuration digests and revision
labels can differ. If adapter behavior changes, regenerate both snapshots.

## Application graph and ASM structural projection

The application graph records software components and configuration: application,
agent, graph, tool, approval-rule, host, state-target, and backend nodes. These are
not new ASM elements. Relationships include tool registration, delegation,
routing, approval requirements, potential writes, and backend use. Each supported
source fact links to a relative `file:line` locator and SHA-256 source hash.

The existing [20-element inventory](ELEMENTS.md) and [notation](NOTATION.md) remain
the theoretical vocabulary. `project_identity(snapshot)` builds the existing
`StructuralIdentity` representation from supported formulas **and** boundary
relationships. Its theoretical drawing then comes from
`StructuralGraph.from_identity(identity)`, preserving the paper's relationship
between identity and its graph. `project_graph(snapshot)` is a convenience for
that same conversion. Application-only details remain in the application graph.

| Supported source structure | ASM projection | Limit of the claim |
|---|---|---|
| Recognized agent constructor and registered tools | Existing elements, bonds, and operation–substrate couplings | Constructor conventions and tool classification produce a partial source projection; review and unknown diagnostics remain visible. |
| Configured approval requirement | Existing `[gated]` annotation | This records a gate in the analyzed configuration, not observed enforcement or a successful approval path. |
| Explicit resolved subagent relationship | Existing `Delegation`, shown as `A_2` | Unresolved or implicit default subagents are not invented. |
| Selected application entrypoint | Existing generic `I_ext→E_s` input boundary | The configured entry interface does not prove a live host or an actual invocation. Nested children gain no independent external boundary merely because they exist. |
| Application membership and named backend | Retained in the application graph | Membership is not ASM containment. A backend name does not establish a sandbox or verified permissions. |
| Native graph routing | Retained in the application graph with a projection diagnostic | A route alone does not establish cognition-dependent `A_s`; opaque Python nodes are not assigned cognition. |

This is a partial **effective** identity in the paper's sense: structure is
mechanically derived from the construction visible in source. It is not an
author's declared architecture or a claim that the full deployed execution
environment has been resolved. The snapshot fact kind `declared` labels source
configuration evidence; it does not set the paper's identity kind. Entrypoint
boundaries separately retain `input_boundary_basis: configured_entrypoint`
metadata. Unknown source structure remains in identity diagnostics. Runtime
outcomes, inventories, and their coverage gaps stay outside this source identity.

```python
from asm.snapshot.model import project_identity, project_graph

identity = project_identity(application_snapshot)
print(identity.summary())       # formulas, input boundaries, and A_2 delegation
print(project_graph(application_snapshot).to_mermaid())
print(project_graph(application_snapshot).to_dot())
```

The CLI uses that same theoretical drawing path:

```bash
asm snapshot --root . --config asm.toml --format mermaid > identity.mmd
asm snapshot --root . --config asm.toml --format dot > identity.dot
```

Drawing output goes to stdout; partial-source diagnostics go to stderr. Add
`--fail-on-incomplete` when a consuming process must reject incomplete analysis.

The existing snapshot `formula` dictionary remains a backward-compatible view of
each composite's internal formula. It is not the full boundary representation;
use `project_identity` for that view. Projection completeness concerns the
adapter's supported source analysis, not proven behavior or a fully resolved
deployment.

An unsupported selected symbol remains an application-graph placeholder with
coverage diagnostics. It does not manufacture an `E_s` element or an input
boundary in the theoretical drawing.

The JSON field `semantic_fingerprint` is the **application graph fingerprint**.
It includes stable logical IDs and configuration details that the theoretical
projection does not express, so an application change can alter this fingerprint
while leaving the projected formulas and boundaries unchanged. It is not an
implementation-independent hash of ASM's theoretical identity, and this release
does not define a separate canonical hash for `StructuralIdentity`.

The application fingerprint normalizes unordered node/edge collections and
object keys. It excludes revision labels, file locations, display labels,
timestamps, evidence IDs and observations. Ordered values inside control-path
attributes remain ordered. Reformatting or a file move can change provenance
and source digests without changing this application fingerprint.

## Policies name the required fact and evidence

Approval-rule nodes preserve independent rule configurations, normalized allowed
decision sets, and explicitly configured interrupt modes. Adding `edit` to the
allowed decisions or switching from `batched` to `per_call` changes the graph
even when the formula still shows the same gate. Merely reordering the allowed
decision alternatives does not change the application fingerprint. Descriptions and payload text
are excluded. A dynamic or invalid interrupt mode remains unknown.

Use a policy owned by the base revision or trusted CI configuration. Do not let
an unreviewed candidate branch weaken its own requirements.

```toml
schema_version = "1"

[[checks]]
id = "approval-configured"
subject = "application-tracker:tracker:tool:track_application"
predicate = "requires_approval"
object = "application-tracker:tracker:tool:track_application"
kind = "declared"

[[checks]]
id = "approved-record-exists"
subject = "application-tracker:tracker:tool:track_application"
predicate = "approved_write"
object = "application-tracker:target:application_record"
kind = "observed"
scenario_id = "approve-and-reject"
```

```bash
asm compare base.json head.json --policy trusted-policy.toml --format json
```

Each check defaults to `expected = "present"`; an explicit scoped negative
requirement can use `expected = "absent"`. Observed requirements must name a
scenario. The base establishes an architectural comparison point, not a compliant
baseline: the head is evaluated independently even if both revisions violate
the same requirement.

| Result | Meaning |
| --- | --- |
| `pass` | Matching evidence establishes the requested scoped fact |
| `fail` | Matching evidence establishes its opposite |
| `unknown` | Required evidence is absent, unsupported, conflicting, unresolved, or scoped to another build/profile |

An empty policy is invalid. Missing nodes or missing relationships cannot pass
vacuously. A source or inventory assertion cannot stand in for an observation.
Checks can have different outcomes in the same report.

## Optional inventory and controlled-test evidence

Pass one or more sanitized JSON files:

```bash
asm snapshot --root head-worktree --config head-worktree/asm.toml \
  --evidence inventory.json --evidence approval-test.json > head.json
```

An example controlled-test envelope:

```json
{
  "schema_version": "1",
  "type": "controlled_test",
  "evidence_id": "approval-run-1",
  "scenario_id": "approve-and-reject",
  "scope": {
    "app": "application-tracker",
    "revision": "sha256:<digest from the source snapshot>",
    "profile": "test",
    "source_digest": "<digest from the source snapshot>",
    "config_digest": "<configuration digest from the source snapshot>",
    "dependency_digest": null,
    "adapter_version": "langchain-family/0.3.0rc3"
  },
  "facts": [{
    "subject": "application-tracker:tracker:tool:track_application",
    "predicate": "approved_write",
    "object": "application-tracker:target:application_record",
    "status": "present"
  }]
}
```

The placeholder digest strings must be replaced with exact values from the
snapshot of the tested tree. All seven scope fields are required and must match.
`dependency_digest` is null only when the snapshot has no dependency manifest;
otherwise supply its exact digest. Binding configuration prevents evidence for
one target mapping from passing after that logical target is pointed at a
different sink. Use a trusted CI producer for blocking checks.

| Evidence kind | Allowed predicates |
| --- | --- |
| Source (`declared`) | `registers_tool`, `requires_approval`, `may_write` |
| Inventory (`inventory`) | `loaded_tool`, `configured_host` |
| Controlled test (`observed`) | `host_presents_request`, `host_returns_decision`, `no_write_before_approval`, `approved_write`, `rejected_no_write` |

Inventories and observations are caller-supplied attestations. The importer
validates types, node references, scenario and scope; it does not authenticate
the author, replay a trace, or cryptographically prove the claim. Stale evidence
is retained as provenance with a scope-mismatch diagnostic and contributes no
determined facts. Conflicting matching observations become unknown. Arbitrary
payloads, credential fields and code are rejected; records include public logical
IDs, locators and hashes rather than source snippets or tool arguments. Choose
sanitized public IDs because the analyzer cannot know whether a project-specific
name itself is private.

## Exit codes and partial comparisons

| Exit | `asm compare` behavior |
| --- | --- |
| `0` | No requested policy/drift blocker; without policy or blocking options this is advisory completion |
| `1` | Invalid snapshot/policy, unsupported schema/adapter, incompatible scope, or unreadable input |
| `2` | Confirmed required-policy failure, or confirmed structural drift with `--fail-on-drift` |
| `3` | No confirmed blocker, but required evidence or a requested blocking comparison remains unknown |

Known violations take precedence over unknown neighboring checks. JSON retains
both. `fingerprints_differ` reports a raw graph difference; `drifted` reports
confirmed change. Each changed row has `determination = confirmed|unknown`.
Losing parser coverage cannot by itself establish a removed capability. Gaps are
scoped so an unknown host does not hide a known source approval change.

`asm snapshot` returns 0 when it successfully produces a report, including an
incomplete one. `--fail-on-incomplete` returns 3 for any unknown area, including
unobserved dependencies/host. Prefer explicit policy checks when only selected
facts must be established.

## Supported patterns and limits

The new path verifies qualified framework imports and follows bounded local
imports, re-exports, aliases and literal collections. It does not import target
modules, evaluate Python configuration, instantiate a framework, or call a
model. Recognized patterns include `create_agent`, selected legacy
`create_react_agent`, literal `HumanInTheLoopMiddleware`, native `StateGraph`
builders with explicit nodes/routes, `ToolNode`, explicit Deep Agents subagents,
and recognized backend kinds.

Literal builder edges do not establish complete native-graph routing. A node,
tool handler, or compiled child may return `Command` destinations, including
`Command.PARENT`, outside those declarations. Until that result channel is
modeled, rc3 marks routing unknown on the action and enclosing graph with
`GRAPH_NODE_RETURN_ROUTING_NOT_MODELED`. Known literal edges remain in the
snapshot. Replacing one with an opaque return route produces an unresolved
change rather than a confirmed removal. See the
[public-repository counterexample](POPULAR_PROJECT_EVALUATION.md#the-routing-defect-that-blocked-rc2).

Dynamic registries, arbitrary wrapper factories, custom middleware, unknown
profiles, default subagents, backend permissions, route-function behavior, and
unmodeled call effects produce diagnostics. Recognition is not full framework
coverage. See [the tested version matrix](framework-compatibility.md),
[the held-out evaluation](heldout-evaluation.md), and
[evidence baselines](evidence-baselines.md).

The [expanded application evaluation](POPULAR_PROJECT_EVALUATION.md) records
real deployment and factory entries that remain unresolved, including required
factory arguments, instance methods, managed factory decorators and custom
orchestration. A successful snapshot command is not successful application
recognition. A model-client dependency alone does not make custom orchestration
a recognized LangGraph or Deep Agents graph.

The source-tree bound is 4,096 Python files / 64 MiB; graph resolution reuses the
64-module / 32-reference-depth bounds. Analysis roots and resolved source paths
are checked after symlink resolution. The published JSON schema is
[`snapshot-v1.schema.json`](schemas/snapshot-v1.schema.json); runtime validation
also checks references, provenance consistency and the computed identity.
