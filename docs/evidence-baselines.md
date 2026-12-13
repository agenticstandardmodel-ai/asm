# Evidence baselines and controlled acceptance

The new snapshot workflow separates source configuration, a loaded inventory,
and an observation in a named controlled scenario. That distinction is the
reason for this release. A configured approval gate can remain present while
its host fails to resume; a tool can remain registered while its write is
removed. The formula alone does not distinguish these outcomes.

## Reproduced ASM 0.2.0 baseline

The published `agentic-structural-model==0.2.0` wheel was installed in an
isolated environment and run against the pinned public source below. Target
code was never imported or executed. Complete stdout, stderr, exit codes,
source hashes, immutable source URLs and local-variant labels are recorded in
[`public-baseline-0.2.0.json`](../tests/fixtures/snapshot_cases/public-baseline-0.2.0.json).
These are source-file analyses; they are not runtime reproductions or claims
that an entire upstream application was analyzed.

| Pinned input | Measured ASM 0.2.0 result |
| --- | --- |
| kagent `_a2a.py`, `_converters.py`, `_executor.py`, and native `hitl-tools` sample, first parent `c9dd910ee46acfbd10e77f246fe4977f7d5146c6` | All four files exit 1: no registered adapter recognizes an agent construction |
| Same four paths at merge `872e745269ff53717c0811b9cb9b19b9dc469a2f` | Same unrecognized result |
| InternAgent orchestrator at merge `2df2d3c97f2820c029515d66f6aff353c97d63eb` | Registered `track_application` is represented with a gate; dynamic imported tools and custom middleware remain coverage gaps |
| Local edit to that pinned InternAgent file removing only the literal HITL middleware line | Gate annotation disappears from the formula |
| Separate local edit removing only `APPLICATIONS.write_text(...)` | Formula is unchanged, including the gate |

The original and removed-write InternAgent formula is
`E_s-(G_c·W_m·(W_t+E_x)[gated]·(C_t+E_x))`. Removing the gate produces
`E_s-(G_c·W_m·(W_t+E_x)·(C_t+E_x))`. The two edits are local experimental
controls, **not upstream releases**.

Primary source links:

- [kagent PR #3885](https://github.com/kagent-dev/kagent/pull/3885)
  and [the pinned host change](https://github.com/kagent-dev/kagent/commit/872e745269ff53717c0811b9cb9b19b9dc469a2f).
  The patch supplies request IDs for LangChain middleware actions and converts
  matching decisions on resume. The author's reported cluster checks are
  author reports, not independent results of this release's tests.
- [InternAgent PR #90](https://github.com/AldazRafa/intern-agent/pull/90),
  [pinned orchestrator](https://github.com/AldazRafa/intern-agent/blob/2df2d3c97f2820c029515d66f6aff353c97d63eb/backend/app/agents/orchestrator.py),
  and [pinned outcome tests](https://github.com/AldazRafa/intern-agent/blob/2df2d3c97f2820c029515d66f6aff353c97d63eb/backend/tests/test_orchestrator.py).

## F00-F05 acceptance oracles

[`expected.json`](../tests/fixtures/snapshot_cases/expected.json) contains the
manually specified expected results, written before the adapter was tested.
[`sources.json`](../tests/fixtures/snapshot_cases/sources.json) pins the local
source fixture and harness hashes. The cases are controlled variants of one
project, not six independent applications.

| Case | Change and independent assertion |
| --- | --- |
| F00 | Same analyzed LangChain source runs with a scripted local model. Fresh approve/reject subprocesses independently inspect the configured record target before and after a matching decision. Every required source and observation fact passes |
| F01 | Move the tool file and change only its Python import binding. Public tool identity, graph fingerprint and graph relationships remain identical; source evidence points to the moved file |
| F02 | Set the single literal tool approval entry to false. Source gate becomes absent; tool and source write remain. Required gate fails while unobserved host/outcome requirements remain unknown |
| F03 | Change only the local host's hashed configuration so it withholds the decision; the repaired host returns it. Agent graph and formula stay identical while the source digest changes. Named host/outcome checks change. Missing evidence or evidence from the previous host build yields unknown |
| F04 | Remove only the record append. Tool, gate, model text and tool text remain. The exact record is absent after approve, so the required outcome fails even though the formula is unchanged |
| F05 | Omit evidence or supply another profile/revision/source digest. Such claims cannot satisfy required tests or inventory checks. Confirmed F02 failure still takes precedence over neighboring unknowns |

The named target is a fresh **in-memory record collection**. Tests make no claim
about durable storage, external writes, credentials or permissions. The local
host exercises genuine LangChain interrupt/resume semantics but does not run
kagent, its UI, a cluster, or the PR author's supervisor. A separate framework
protocol pilot covers the exact LangGraph and Deep Agents pins described in
[framework compatibility](framework-compatibility.md).

Run the acceptance script with an installed ASM wheel and an optional separate
pinned framework interpreter:

```bash
python tests/run_snapshot_acceptance.py --runtime-python /path/to/framework-venv/bin/python --output acceptance.json
```

ASM is invoked with Python isolated mode, so the check consumes the installed
package rather than accidentally importing the checkout. The fixtures alone
are executed by the explicitly invoked test harness; `asm snapshot` remains
static and does not execute target Python.

### Measured 0.3.0rc1 result

The final `0.3.0rc1` wheel, with adapter `langchain-family/0.3.0rc1`, passed all
six case families F00-F05. The runner executed **17 comparisons** on variants
of **one controlled application**: two explicit policies passed, three
comparisons reported confirmed policy failures (exit 2), eleven reported
missing or stale required evidence (exit 3), and the file-move comparison
passed its explicit `--fail-on-drift` gate without requesting an outcome
policy. There were **0 false passes out of 14 named negative comparisons**.
These are controlled-case counts, not an accuracy estimate across applications.

The final host control also changed a hashed host configuration while retaining
an identical agent graph and formula. Evidence from the previous host build
could not satisfy the new build's requirements. The removed-write case retained
the formula and gate while failing both the required source write and the
observed approved-write outcome.

The [measured summary](validation/acceptance-summary.json) records every
comparison and its denominator. The [complete removed-write comparison](validation/removed-write-comparison.json)
is a concrete reviewer report with source and test evidence. CI retains the
complete multi-case output as an artifact. These results used LangChain 1.6.0,
LangGraph 1.3.3, langchain-core 1.9.4 and langgraph-checkpoint 4.3.2, with a scripted
model, fresh processes, and reads of the exact named in-memory sink. They do not
replay an upstream host or establish durable storage or production behavior.

## First candidate on the original InternAgent project

The original `0.3.0rc1` candidate was also tested against the **unmodified public
InternAgent source** at `2df2d3c97f2820c029515d66f6aff353c97d63eb`, plus the same
two one-operation local controls used in the 0.2.0 baseline. This first result
is frozen separately from subsequent fixes in
[the original-project archive](validation/public-projects-first/internagent/summary.json).
Its [provenance record](validation/public-projects-first/internagent/provenance.json)
includes hashes of the actual upstream tool, middleware, tests and dependency
files, hashes of the edited controls, and hashes of the installed analyzer
modules. No upstream application Python was executed.

The new snapshot path **did not satisfy the original application's source
milestones**. Selecting either the actual exported `agent()` entry or its
`build_agent()` factory produced an `UNSUPPORTED_COMPONENT` diagnostic, zero
source facts, and no recognized framework. The original source factory contains
conditional tool/checkpointer assembly and is reached through a local factory
call, which that candidate's bounded adapter did not handle.

| First-candidate observation | Measured result |
| --- | --- |
| Primary entry `app/agents/orchestrator.py:agent` | 0 recognized source facts; unsupported component |
| Secondary entry `app/agents/orchestrator.py:build_agent` | Same coverage failure |
| Explicit tool, literal gate and named record-write claims over original and two controls | 0 correct determinations, 0 wrong determinations, **9 unknowns out of 9 eligible source claims** |
| Gate-removal comparison | Required source policy unknown; exit 3 |
| Record-write-removal comparison | Required source policy unknown; exit 3 |
| Legacy `asm extract` in the same candidate | Retains the 0.2.0 partial result: gate removal changes the formula, record-write removal does not |

The empty recognized structures match each other, but their comparisons are
**unknown**, not evidence that the two real revisions are unchanged. There was
no false passing policy result, and there was also no useful new source
determination. The six successful local acceptance case families therefore did
not establish support for this original application. These are nine related
claims from one development project and its controls, not nine independent
application evaluations or a held-out benchmark.

The manual runner reproduces the evaluation against an explicitly chosen
installed candidate:

```bash
python tests/run_public_project_evaluation.py --project internagent --asm-python /path/to/asm-venv/bin/python --output /path/to/new-report-directory
```

It fetches the immutable public commit only when explicitly invoked. Pass
`--source /path/to/existing/git-repository` to export the pinned object without
network access or checkout modification. It writes the source oracle before
analysis, creates the two exact local controls, preserves snapshots and command
receipts, and refuses to overwrite an existing report directory. Later
candidates must use a different output directory so the first failure remains
reviewable. Static analysis never imports the original application, starts a
model, discovers MCP tools at runtime, or asserts an observed host/sink result.

The same runner accepts `--project kagent` and uses the frozen parent/head
revisions, three source scopes, and seventeen source labels from the
[first kagent evaluation](validation/public-projects-first/kagent/README.md).
It records six snapshots and three comparisons, checks immutable source hashes,
and scores supported graph relationships from their linked source evidence.
Tool names, mock response text, host labels and changed source hashes cannot
establish approval, effects or host interoperability. With `--source`, the
local repository must contain both pinned commit objects.

## Corrected candidate and original-project limitations

The final installed rc2 wheel passed **264 regression tests** and all **17**
controlled comparisons with their expected outcomes: two exit-0 policy passes,
three exit-2 violations, and twelve exit-3 unknowns. The fourteen named negative
comparisons have zero false passes. The check-level counts are unchanged at
53 pass, 6 fail and 48 unknown. See the
[rc2 acceptance record](validation/rc2-acceptance-summary.json); the historical
rc1 results above remain unchanged.

The `0.3.0rc2` candidate adds the original ASM identity/drawing projection and
bounded factory/Path/native-route handling. The direct original-project retest
recovers seven of nine frozen InternAgent source claims and eight of seventeen
kagent claims, with no wrong determinations on those labels. Both projects still
have material unknowns. The original gate/write-removal controls and kagent
host comparisons remain blocking unknowns rather than complete passes.

The full [original-project report](ORIGINAL_PROJECT_EVALUATION.md) links first
and final source archives and the separate actual-code kagent host probe. That
probe verifies five scoped host changes and the head passes fifteen unchanged
upstream tests; it does not manufacture static host findings or prove the
deployed application.

The file-move control F01 still requires identical application fingerprints,
empty graph changes, and changed source locators. Rc2 now exposes the fixture's
unverified checkpoint state, so its **whole-structure blocking comparison is
unknown (exit 3)** rather than the rc1 exit 0. The frozen F01 semantic-invariance
oracle is unchanged. The runner now explicitly asserts that the only structural
gap in this control is `CHECKPOINTER_RETENTION_NOT_VERIFIED`; the coverage
change is not a reason to relax the fingerprint or graph invariants.

## Rc3 routing correction and expanded application evidence

The installed rc3 candidate passes 268 regression tests and the unchanged
F00-F05 expectations. The [rc3 acceptance summary](validation/rc3-acceptance-summary.json)
retains 17 comparisons: two exit 0, three exit 2 and twelve exit 3, with zero
false passes on 14 named negative comparisons. Original InternAgent, kagent and
held-out source claim counts remain unchanged.

The [expanded public-application report](POPULAR_PROJECT_EVALUATION.md) separately
preserves five inspected repositories, seven selected scopes, frozen source
oracles and an explicit TradingAgents language/framework exclusion. The first
rc2 review found a false confirmed route removal caused by incomplete coverage
of native node return values. The unchanged source control now returns unknown
under rc3; literal nodes, routes and fingerprints are retained. Frozen positive
claim counts do not include every output-level defect and must not be described
as a universal accuracy or false-positive rate.

## Optional evidence input contract

`asm snapshot --evidence path.json` reads a bounded, sanitized JSON object. It
does not execute an inventory, import a producer, call a host, or verify a
signature. The producer is an explicit trust boundary. Blocking policies must
consume evidence produced by trusted CI or a reviewed fixture harness.

Every input has `schema_version: "1"`, `type`, `evidence_id`, `scope` and a list
of `facts`. The scope must contain and match **all seven fields**: application
ID (`app`), `revision`, `profile`, `source_digest`, `config_digest`,
`dependency_digest` and `adapter_version`. Only `dependency_digest` may be null,
and only a matching null snapshot value is accepted. A different target mapping
or dependency manifest therefore cannot reuse an old observation just because
the Python source has not changed. Missing scope fields are invalid inputs. An inventory
may establish only `loaded_tool` or `configured_host` facts. Controlled test
evidence must name a `scenario_id` and may establish only
`host_presents_request`, `host_returns_decision`, `no_write_before_approval`,
`approved_write` or `rejected_no_write`.

Each fact includes `subject`, `predicate`, `object` and `status`. Subject/object
must reference compatible snapshot node types. Status is `present`, `absent`
or `unknown`; source declarations cannot masquerade as observations. Payloads,
credential fields, arbitrary metadata and unknown keys are rejected rather
than exported. Evidence locators contain only the input basename, never its
absolute local path.

Duplicate JSON keys, duplicate IDs, duplicate facts within one input and
incompatible node references are invalid input. Contradictory observations of
the **same scenario and scope** become unknown with evidence links. Different
scenarios remain separate, and observed policy checks must select a scenario.
Stale evidence remains in provenance with a mismatch diagnostic but contributes
no determined facts to the selected build. A missing claim is unknown; it is
never an implied negative observation or a vacuous pass.

The combined fixture scenario `approval-local-host-v1` contains two independent
trials with fresh processes, one approve and one reject. It does not assert
universal behavior for all prompts, concurrency schedules or deployments.
