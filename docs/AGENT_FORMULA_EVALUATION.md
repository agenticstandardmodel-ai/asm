# Public agent formula evaluation

## What changed in the measurement

ASM's primary product is a structural formula for an underlying agent. The
earlier [public-application evaluation](POPULAR_PROJECT_EVALUATION.md) measured
configured entrypoint closure, relationships and evidence. Its all-unknown
application rows obscured formulas that the legacy extractor could already
produce inside those applications. Those historical results remain valid for
their stated application scope; they were the wrong primary denominator for
agent-formula coverage.

The **0.3.0rc4 candidate** introduces a separate source-definition analysis.
This evaluation reads the actual underlying construction files at the same
pinned revisions. It measures definitions, formulas, source-supported structural
detail and unresolved fields. A generic core is counted as a formula, but not as
recovery of an agent's distinctive capabilities.

The measured candidate finds **all seven frozen standard constructor sites**
and emits **eight composite formulas**, including GPT Researcher's literal
child. Five definitions have only a generic core. Two have additional structure:
InternAgent's gated filesystem write and GPT Researcher's parent-child
composition. **No selected definition has complete coverage.** Four native or
managed source scopes still produce no agent formula.

## Repositories and scope

| Repository | Pinned revision | Underlying source selected |
| --- | --- | --- |
| [InternAgent](https://github.com/AldazRafa/intern-agent/tree/2df2d3c97f2820c029515d66f6aff353c97d63eb) | `2df2d3c97f2820c029515d66f6aff353c97d63eb` | `backend/app/agents/orchestrator.py` |
| [DeerFlow](https://github.com/bytedance/deer-flow/tree/b11bcfe94a6bbb29eb21bb3b7fc15608dcdf39a5) | `b11bcfe94a6bbb29eb21bb3b7fc15608dcdf39a5` | Lead agent, subagent executor, SDK factory and embedded client under `backend/packages/harness/deerflow` |
| [GPT Researcher](https://github.com/assafelovic/gpt-researcher/tree/38bfe6814ef48dd9b8787b5f851a3c18236848ef) | `38bfe6814ef48dd9b8787b5f851a3c18236848ef` | `deep_agents/agent.py`; native `multi_agents/agents/orchestrator.py` separately |
| [Open SWE](https://github.com/langchain-ai/open-swe/tree/4205507f27ad29e1f48ce4a4b89e84054b3d7bef) | `4205507f27ad29e1f48ce4a4b89e84054b3d7bef` | Current managed agent in `mda/agent.py` |
| [kagent](https://github.com/kagent-dev/kagent/tree/872e745269ff53717c0811b9cb9b19b9dc469a2f) | `872e745269ff53717c0811b9cb9b19b9dc469a2f` | Native HITL sample `python/samples/langgraph/hitl-tools/hitl_tools/agent.py` |
| [Open Deep Research](https://github.com/langchain-ai/open_deep_research/tree/1b7d2e80db9faa586165c60e09096dbbfd483a64) | `1b7d2e80db9faa586165c60e09096dbbfd483a64` | Native supervisor/researcher source `src/open_deep_research/deep_researcher.py` |

These are selected files, not an exhaustive repository scan. The manifest was
frozen before the new command's first run. It distinguishes standard constructor
sites from unsupported native/managed construction; zero standard sites is
never interpreted as zero agents. This is a development evaluation, not an
independent estimate of ecosystem accuracy. AI Hedge Fund's custom LangChain
model-client orchestration and TradingAgents' current TypeScript/Vercel SDK
exclusion remain documented in the earlier report; they are not quietly
substituted with historical implementations or included in the new denominator.

## Installed-package results

| Underlying source scope | Standard sites recovered | Composite formulas | Detail recovered | Complete definitions | CLI result |
| --- | ---: | ---: | --- | ---: | --- |
| InternAgent `build_agent` | 1 / 1 | 1 | Core, registered `track_application`, source-proven filesystem write, literal approval gate | 0 | Incomplete, 3 |
| DeerFlow lead factory | 2 / 2 | 2 | Separate bootstrap and normal branch cores | 0 | Incomplete, 3 |
| DeerFlow subagent executor | 1 / 1 | 1 | Core | 0 | Incomplete, 3 |
| DeerFlow SDK factory | 1 / 1 | 1 | Core | 0 | Incomplete, 3 |
| DeerFlow embedded client | 1 / 1 | 1 | Core | 0 | Incomplete, 3 |
| GPT Researcher standard Deep Agents | 1 / 1 | 2 | Parent and literal researcher child, `A_2`, three unresolved tool references retained | 0 | Incomplete, 3 |
| GPT Researcher native Chief Editor | Unsupported native contract | 0 | No agent formula | 0 | No supported definition, 1 |
| Open SWE current managed agent | Unsupported managed contract | 0 | No agent formula | 0 | No supported definition, 1 |
| kagent native HITL agent | Unsupported native contract | 0 | No agent formula | 0 | No supported definition, 1 |
| Open Deep Research native agents | Unsupported native contract | 0 | No agent formula | 0 | No supported definition, 1 |

DeerFlow's five constructor sites are definitions and construction alternatives,
not five simultaneously deployed agent instances. GPT Researcher contributes
one top-level constructor definition and two composites. Its child is not
counted as another constructor call.

### Actual formulas

Composite names are shortened here for readability; the JSON preserves full
source IDs and evidence locations.

| Agent definition or composite | Formula | Meaningful remaining gaps |
| --- | --- | --- |
| InternAgent copilot | `E_s-(G_c·W_m·(W_t+F_s)[gated]·(C_t+E_x))` | Dynamic MCP tools, custom middleware, retention configuration and initialization |
| Each of the five DeerFlow definitions | `E_s-(G_c·W_m·(C_t+E_x))` | Dynamically assembled tools, middleware, runtime configuration and delegation |
| GPT Researcher parent | `E_s-(G_c·W_m·(C_t+E_x))` | Closure-produced tool effects and model/profile-dependent harness capabilities |
| GPT Researcher child | `E_s-(G_c·W_m)` | Closure-produced tool effects and inherited/profile-dependent capabilities |

GPT Researcher's parent and child are joined by the original `A_2` delegation
relationship. The child returns through that boundary and has no separately
invented external response coupling. The ordinary parent response is an ASM
constructor/interface convention, not a measured network operation.

![Partial GPT Researcher identity drawn by the existing ASM renderer](validation/agent-formulas-rc4/gpt-researcher-formula.svg)

This is the installed command's actual partial identity, rendered through the
unchanged ASM drawing model. Unresolved tools and harness contributions are
listed in the JSON and [drawing coverage report](validation/agent-formulas-rc4/gpt-researcher-drawing-coverage.txt);
their omission from the drawing does not establish their absence.

InternAgent's `W_t+F_s` has source-effect evidence from the exact
`Path.write_text` receiver at `app/agents/orchestrator.py:68`. Its literal
approval policy is configured source structure; no enforcement or successful
runtime write is claimed. All these identities use `kind="declared"`, and
runtime reachability is `not_assessed`.

### Tool resolution, separate from formula count

| Owner | Explicit registered references visible in source | Resolved tool bindings | Source-proven operation/substrate | Interpretation |
| --- | --- | --- | --- | --- |
| InternAgent copilot | `track_application` plus an unresolved starred inventory | 1 named binding; total inventory unknown | `W_t+F_s` for `track_application` | One useful capability recovered; additional tools unknown |
| GPT parent | `quick_search` | 0 / 1 | None | Reference and evidence retained; closure binding unresolved |
| GPT researcher child | `quick_search`, `deep_research` | 0 / 2 | None | Two supplied references, not two resolved capabilities |
| DeerFlow definitions | Assembled variables, conditionals or keyword spreads | Inventory totals unknown | None | Core-only formulas; no capability completeness percentage |

GPT's three registration occurrences refer to two distinct closure bindings.
Names, classifier guesses and unexpanded defaults are not counted as proved
capabilities. Heuristic operation/substrate terms in supported fixtures retain
low confidence and explicit review metadata. Current Deep Agents profiles can
filter even caller-supplied tools and alter harness contributions, so unresolved
profiles cannot establish an effective tool inventory. See the
[official profile contract](https://docs.langchain.com/oss/python/deepagents/profiles).

## What improved over the legacy extractor

The [archived rc3 baseline](validation/agent-formulas-legacy-rc3/) was collected
at the underlying agent files, with the original source oracles and command
output retained. Across the six standard-constructor files it emitted six
composites. The new path emits eight.

| Case | Legacy result | New source-definition result |
| --- | --- | --- |
| DeerFlow lead | First constructor in `ast.walk` order; normal branch only | Both construction alternatives, each with a source ID and conditional context |
| GPT Researcher Deep Agents | Parent only; local literal child unresolved | Parent, researcher child and `A_2` recovered independently of unresolved tools |
| InternAgent write | Heuristic operation with generic `E_x` substrate fallback | Exact source evidence yields gated `W_t+F_s` |
| Parameterized factories | Some legacy formulas possible, but application snapshot entry resolution rejected required arguments | Direct definition analysis preserves known structure without inventing runtime arguments |

The old and new commands use different projection contracts. Removing legacy
blanket filesystem/workflow assumptions from the new source-declared formula
is not a detected architectural change in the unchanged upstream source. The
existing `extract`, `diff`, `snapshot` and `compare` behavior is preserved.

## Theory and validation

The original 20 elements, formula AST, boundary classes and drawing renderers
are unchanged. The new path creates ordinary `StructuralIdentity`, `Composite`
and `Delegation` objects, so the existing theoretical drawings remain available.
Application snapshot and legacy adapter source are also unchanged from merged
rc3; hashes are recorded in the [summary](validation/agent-formulas-rc4/summary.json).

| Check | Result |
| --- | --- |
| Full installed-wheel regression suite | 310 passed |
| New definition semantics and negative controls | 35 passed within that suite |
| New CLI/API-facing command and reference-metadata tests | 7 passed within that suite |
| Public source replay | 6 repositories, 10 selected source scopes, unchanged pinned sources |
| Review of emitted formulas and source-effect claims | Recorded separately from automatic constructor counts |
| Wheel and source-archive metadata | Strict Twine validation passed |
| Target application execution or model calls | None |

Independent review found and corrected visible constructor/Path mutation,
late-bound global/closure references, and a duplicated child external-response
boundary. The focused negative cases remain in the regression suite. Aliased
and renamed tools resolve reference status through function-source evidence,
not coincidental public-name equality.

This candidate improves agent discovery and partial formula construction. It
does **not** yet meet the complete agent-DNA ambition. The next acceptance work
must recover bounded closure/tool factories, model actual framework/profile
contributions, and derive native LangGraph and managed agent cores with correct
tool ownership. A native graph node or an `Agent` class name alone is not a
valid proof of generative cognition.

## Reproduce and inspect

Install the candidate wheel in a clean environment, then run this manual harness
from the ASM checkout. It exports the exact pinned Git object and invokes ASM
in isolated Python mode. Upstream Python is only read and parsed.

```bash
python tests/run_agent_formula_evaluation.py \
  --project gpt-researcher \
  --source /path/to/gpt-researcher \
  --asm-python /path/to/asm-venv/bin/python \
  --output /tmp/gpt-agent-formulas
```

Omit `--source` to fetch the one public revision. Choose a new empty output
directory for each replay. The runner checks source hashes and preserves command
receipts; it does not automatically award correctness to newly emitted claims.

| Evidence | Location |
| --- | --- |
| Frozen source selections and expected sites | [Manifest](../tests/fixtures/agent_projects_manifest.json) |
| Legacy declared/effective runs and source oracles | [Baseline archive](validation/agent-formulas-legacy-rc3/) |
| Installed-candidate reports and receipts | [rc4 archive](validation/agent-formulas-rc4/) |
| Table data | [CSV](validation/agent-formulas-rc4/public-agent-results.csv) |
| Counts, code hashes and measured wheel identity | [Summary JSON](validation/agent-formulas-rc4/summary.json) |
| Independent source-contract and public-result review | [Review](validation/agent-formulas-rc4/independent-review.md) |

The measured wheel SHA256 is
`7098acfd4c64dfbedd00856befdd057a3bd53996a2550e045904a67b1a4f8f7c`;
the agent-definition module SHA256 is
`93ce15b8f04b36318dd49c642cc9447755c138ff52a9edc2a15d8a97aab41478`.
