# ASM 0.3 engineering decisions and release plan

## Goal

Make ASM useful as a structural test of the underlying Python agents. Find each
supported agent definition, derive its formula with source evidence, and keep
unresolved capabilities visible. LangChain, LangGraph and Deep Agents are the
target framework family. Application relationships and cross-revision checks
remain a separate layer, rather than a prerequisite for an agent formula.

## Agent-first correction in rc4

The public-application evaluation exposed a scope mistake: requiring a whole
application factory to resolve concealed usable formulas for agents inside it.
The legacy extractor can already emit some formulas, but it selects only its
first constructor, misses local child specifications and cannot distinguish
alternative construction sites. Those are agent-formula problems.

The new `asm.agents` path inspects source definitions directly and reuses the
original formula and drawing objects. It does not relax the application
snapshot's stricter entrypoint-resolution contract. Qualified constructors are
enumerated in lexical scope; parameters remain unknown; bindings are interpreted
as of the call site; conditional alternatives are separate definitions. Known
fields survive unresolved neighboring fields. Supported child specifications
become composites and `A_2` relationships, while ordinary software nodes remain
outside the agent formula unless an agent contract is established.

Acceptance is measured per definition and composite: source sites found,
formulas emitted, generic cores versus additional structural detail, registered
tools and capabilities resolved, children/delegations recovered, and remaining
unknown fields. Completeness and formula content are independent. Host outcomes
and full application coverage do not belong in this denominator. See
[Agent definitions](AGENT_DEFINITIONS.md) and the
[agent formula evaluation](AGENT_FORMULA_EVALUATION.md).

The next priorities are bounded tool-factory and closure binding, explicit
version/profile-aware harness contributions, and a supported cognition contract
for native LangGraph agents and Managed Deep Agents. Generic core formulas are
a useful intermediate result; they do not satisfy the full agent-DNA ambition.

## Earlier application-evidence work

The December 2026 engineering blueprint supplies the first acceptance slice:
an approval rule, a host returning its corresponding decision, and an application
record operation. They remain separate facts and checks.

## Architecture review

The 0.2 implementation's element inventory, formula AST, static module loader,
tool metadata and classification remain useful. Its extraction path selects a
single constructor and `asm diff` compares declared/effective formulas from the
same source. Those semantics cannot answer cross-revision relationship or
outcome questions. Extending `diff` silently would break its existing contract.

The new `asm.snapshot` package therefore supplies an additional application
analysis path:

1. Strict data configuration selects stable application/component/target IDs and
   explicit source symbols.
2. The source adapter follows supported construction references under one root,
   reusing the static loader and classifier without executing target code.
3. A versioned typed graph holds relationships and per-fact source evidence.
4. A partial structural projection uses the existing ASM formula and boundary
   model. A separate application graph fingerprint drives configuration and
   relationship comparison; it is not a second theoretical ASM identity.
5. Optional inventories and controlled-test attestations are validated and
   bound to source/profile/revision. They cannot impersonate source or each other.
6. Comparison reports confirmed and unresolved differences; explicit policy is
   evaluated independently on the head using pass/fail/unknown outcomes.

This release favors explicit uncertainty over universal pattern claims. Deep
Agents defaults can depend on version, profile, middleware and permissions.
The new path does not treat an identifier containing `sandbox` as proof of
isolation. A public function name remains a classifier input, not proof of a
write; target relationships use resolved source operations.

## Build work and gates

| Blueprint item | Implemented deliverable | Acceptance evidence |
| --- | --- | --- |
| B1 Freeze evidence | Hand-authored F00-F05 controls, public revision/source metadata and 0.2 baselines; held-out whole project chosen before tuning | `tests/fixtures/snapshot_cases`, `heldout_manifest.json` |
| B2 Application graph | Stable IDs, schema validation, evidence locators, canonicalization and formula projection | Provenance/file-move invariance and graph-only-drift tests |
| B3 Source adapters | Explicit entries; qualified imports; literal tools/gates; narrow exact-target writes; unresolved diagnostics | Source regression cases and installed-wheel acceptance |
| B4 Host and sink checks | Data-only evidence importer; separate host/ordering/approve/reject facts | Controlled local real-framework fixtures and independent sink reads |
| B5 Compare and CI | New snapshot/compare CLI, versioned reports, policies, exit codes, wheel validation | Required missing/stale/conflicting evidence cannot pass |
| B6 Pattern expansion | Native LangGraph declarations and explicit Deep Agents composition/backend kinds | Supported-pattern tests plus separately scored held-out application |

## Theory and original-project acceptance

Through rc4 the 20 elements, original formula AST, boundary notation, and theoretical drawing
implementation remained unchanged. The snapshot projection reuses those objects,
including known `A_2` delegation and configured `I_ext` entry boundaries. The
application graph additionally records software identities, approval-rule
configuration, host identity, and target relationships. Those are not new
elements. Its fingerprint must not be interpreted as the paper's
implementation-independent structural identity.

The first actual-source candidate retest found that InternAgent's factory chain
was unsupported and that kagent's native graph was only partially recovered.
These results are preserved in [the first-run archive](validation/public-projects-first/).
Controlled fixtures and a separate held-out application do not establish support
for these original development projects. The original-project report and its
remaining unknowns are release evidence, even when the regression suite passes.

The release candidate is `0.3.0rc5`. Its agent-focused increment extends the formula
AST with the manuscript's explicit motifs and adds bounded source effects,
closures, native recognition, literal configuration and structural comparison.
The inventory remains provisional and no new element is introduced. The
[conformance matrix](THEORY_CONFORMANCE.md) and
[milestone evaluation](AGENT_FORMULA_MILESTONE.md) supersede rc4's theory and
agent-coverage claims without changing the preserved application measurements.

A release tag and PyPI upload are separate
publishing actions. The PR contains source, tests, docs and CI changes ready for
review; it does not modify the website builder or production integration.

## Release validation

Run the existing regression suite and new tests, build sdist/wheel, validate
metadata with `twine check --strict`, and run the acceptance cases from the
installed wheel in an isolated consumer environment. The optional pinned runtime
job exercises real framework approval protocols without live services. The
independent held-out report states eligible/correct/wrong/unknown claims and
keeps its source-only denominator separate from failing runtime controls.

A low-friction source-only demo shows unchanged approval and formula, a removed
record-write relationship, and unknown host evidence. It is suitable for an
advisory PR integration. Teams can enable blocking only for declared requirements
whose evidence producers and trusted policy configuration are wired correctly.

## Follow-up boundaries

The candidate does not establish arbitrary Python behavior, universal runtime
approval enforcement, permission/isolation guarantees, all middleware/tool
factories, every Deep Agents profile, or every LangGraph dynamic route. Additional
patterns need specific fixtures, negative controls and a new adapter revision
when interpretation changes. Wider accuracy claims need more independent whole
projects; one held-out application is only one measurement.

## Priorities established by the expanded public evaluation

The [December 13 public-repository report](POPULAR_PROJECT_EVALUATION.md) replaces
assumptions about popular repositories with pinned source measurements. The
immediate routing-completeness defect is fixed in rc3. Further application
coverage requires the following work, in this order:

1. Recover real construction roots through bounded parameterized factories and
   instance methods. Preserve argument/configuration provenance and unknown
   values. Add negative controls for aliasing, mutation, alternate returns and
   runtime-dependent branches; do not create an easier wrapper around the app.
2. Define a versioned Managed Deep Agents construction contract and decorator
   handling. Treat unavailable package source, context/catalog values and
   external dependencies as explicit boundaries.
3. Model native `Command`, `Send`, conditional returns and nested parent routing
   with correct owner scope. Keep absence unknown until all relevant return
   channels are covered. The rc3 guard must remain until this analysis exists.
4. Add build-scoped inventory producers for dynamic tools, middleware, skills,
   subagents and backends, with source provenance and profile/dependency binding.
   Their observations must remain separate from source-derived structural theory.
5. Require broad application coverage and labeled negative controls before
   claiming a general LangChain-family DNA test. The newly inspected apps are
   now development cases; choose fresh whole-project holdouts for later claims.

AI Hedge Fund's custom orchestration and TradingAgents' TypeScript/Vercel AI SDK
implementation are separately classified. They must not silently expand or
distort the current Python framework adapter's support denominator.
