# Independent review: agent-definition contract

## Source-review conclusion

No remaining blocker was found in the scoped constructor-binding, filesystem-proof, child-response, and confidence-metadata fixes reviewed here. All four preserved failing cases pass against the reviewed source. This conclusion is limited to those regressions and the contract review; it is not a claim that all capabilities of the public agents are resolved.

Reviewed `asm/agents.py` SHA-256: `93ce15b8f04b36318dd49c642cc9447755c138ff52a9edc2a15d8a97aab41478`.
Independent reproduction script SHA-256: `4e1b791df66faa1a387831c60400ac07c22240689148004c2d44b89d9fd95f67`.

The review read the new source, command/API guide, README/release-plan changes, public evaluation runner and frozen six-repository/ten-scope manifest. It did not modify ASM core, import the target projects, run a model, install target dependencies, or transform public source.

## Blocking failures preserved and fixed

| Preserved case | Original failure | Reviewed result |
|---|---|---|
| `global_constructor_rebound_later` | A function called a global constructor name that was subsequently rebound. The analyzer incorrectly reported a verified LangChain agent and `complete=true`. | No verified framework definition is emitted; the result is unresolved. |
| `global_tool_receiver_rebound_later` | A tool referenced a global `Path` receiver that was rebound to a non-Path object after function definition. The analyzer incorrectly emitted a source-proven `W_t+F_s`. | The filesystem proof is removed. Remaining `W_t+E_x` is explicitly heuristic and requires review. |
| `closure_tool_receiver_rebound_later` | The same error occurred for a late-bound closure cell in a nested tool function. | The filesystem proof is removed; the retained name-based coupling is marked for review. |
| `compiled_child_response` | A Deep Agents child supplied through `runnable` had `A_2` delegation and also an invented independent external response channel. | Incoming `A_2` determines the child-relative return boundary; its response-only `C_t+E_x` is removed. |

The four PASS results validate those specific corrections. In particular, they do not prove that the two retained heuristic `W_t+E_x` classifications describe actual writes. Their `capability_basis` and `metadata.review` now identify that uncertainty.

Original source cases and failing raw reports are preserved with the accompanying review-case artifacts. Corrected raw reports and an exact module/script hash receipt are in `final-reviewed-source/`. Earlier corrected reports remain in `final-source-retest/`; neither earlier run was overwritten.

Independent replay command used:

```bash
PYTHONPATH=<asm-checkout> <analysis-python> <review-cases>/review_probe.py --output <new-empty-output-directory>
```

Only ASM is imported. The case files are parsed as source.

## Formula and theory contract

- The original twenty elements, formula AST, existing input-boundary notation and `A_2` relationship are reused. `A_2` remains a relationship, not an added element.
- The new identity is `kind="declared"` and records source definitions. It does not claim a resolved runtime deployment. The top-level parent response is an explicit constructor-interface modeling convention, not an observed host or network call.
- A child formula embedded under `A_2` has no response-only external coupling. Its own explicit communication capabilities, if proven, may still appear.
- Automatic Deep Agents `W_s`, filesystem read/write and sandbox execution terms are omitted unless supported evidence supplies them. This avoids copying legacy default-harness assumptions into the new partial source identity.
- An operation/substrate row is marked `source_effect` only for the currently supported exact Path-write proof. Other classification rows remain heuristic with low confidence and review metadata. Retaining a heuristic row in a formula must not inflate a count of source-proved capabilities.
- Source tool-reference status is matched through the resolved callable source witness, not variable/public-name equality. This preserves aliases and renamed tools without falsely resolving unrelated expressions that happen to share a public name.
- Native `StateGraph` membership, `invoke` calls, route names and `Agent` suffixes alone do not establish a cognitive-agent constructor. Current Open SWE managed construction remains unsupported rather than receiving a fabricated standard Deep Agents contract.

## Report and denominator review

The runner records constructor sites, composite formulas, delegation, core-only versus additional structure and completeness separately. Its explicit `capability_correctness="requires_source_review"` correctly prevents formula counts from becoming an automatic correctness score. Runtime reachability remains unassessed.

For GPT Researcher, the frozen manual expectation is one supported parent constructor site plus one embedded literal researcher child. A successful discovery should therefore have one top-level definition containing two formula composites and one `A_2`, not two constructor entries. Declared registrations are parent 1 and child 2; there are two distinct tool bindings across those three owner-specific occurrences. Unknown callable effects must not be reported as an empty tool inventory or as zero agents.

Current Open SWE has one managed constructor site and two managed child-specification sites in the selected source. Conditional synchronous names are alternatives of one site; runtime instance counts remain unknown. Unsupported native/managed scopes must not be assigned a zero-agent oracle.

The final public formulas and capability rows must be copied from actual installed-candidate JSON, not from the older legacy output or a manually proposed minimum formula. The agent-level public replay is a distinct step from these four static control cases.

## Framework-profile evidence

The [official profiles guide](https://docs.langchain.com/oss/python/deepagents/profiles), checked 2026-12-13, describes model/provider-selected harness configuration, exclusions affecting supplied and middleware tools, and separate model-profile resolution for children. The [official excluded-tools reference](https://reference.langchain.com/python/deepagents/profiles/harness/harness_profiles/HarnessProfile/excluded_tools) identifies these exclusions as model calibration rather than a security boundary.

Installed official Deep Agents 0.7.49 source corroborates profile resolution and final exclusion middleware. This is framework-contract evidence, not proof that either public project resolved that exact environment. GPT Researcher specifies only `deepagents>=0.7.8` and chooses its model at runtime. Its explicit backend binding does not establish a closed effective tool inventory.

## Installed rc4 public replay review

The first isolated-wheel reports under `docs/validation/agent-formulas-rc4/` were independently reviewed against all ten selected source scopes at their frozen revisions. Every report identifies candidate `0.3.0rc4` and the same reviewed `asm.agents` module hash above. All ten selected source hashes, all constructor-site expectations and all 22 emitted source-evidence witness records matched the actual pinned source files. Every capability/reference evidence ID points to a retained witness. All formula element lists stay within the original twenty-element inventory.

The receipt `asm-agent-contract-public-rc4-review.json` records source hashes, report hashes, the exact formulas, per-owner references, capability rows and verification results. It reports no verification errors. This review did not rerun target code or alter any first-wheel report.

### Exact emitted formulas

The following formulas are copied from the installed-candidate JSON, not predicted from the earlier legacy output. `C_t+E_x` in a root core is the documented response-interface convention. It does not count as a directly observed external operation.

| Selected scope | Definition entries / composite formulas | Exact formula output | Coverage interpretation |
|---|---:|---|---|
| InternAgent copilot | 1 / 1 | `E_s-(G_c·W_m·(W_t+F_s)[gated]·(C_t+E_x))` | One exact source write plus configured approval. Additional tools, middleware, call effects and checkpoint retention remain unknown. |
| DeerFlow lead alternatives | 2 / 2 | Each: `E_s-(G_c·W_m·(C_t+E_x))` | Two conditional construction sites; dynamic tool/middleware assembly unresolved. |
| DeerFlow subagent factory | 1 / 1 | `E_s-(G_c·W_m·(C_t+E_x))` | Standalone source-definition view of its factory; ownership/delegation into a live parent is not inferred. |
| DeerFlow SDK factory | 1 / 1 | `E_s-(G_c·W_m·(C_t+E_x))` | An alternative construction API; no extra deployed instance is asserted. |
| DeerFlow embedded client | 1 / 1 | `E_s-(G_c·W_m·(C_t+E_x))` | Keyword-spread construction remains partially unresolved. |
| GPT Researcher standard Deep Agents factory | 1 / 2 | Parent: `E_s-(G_c·W_m·(C_t+E_x))`; researcher: `E_s-(G_c·W_m)` | One explicit `A_2`; all three owner-specific tool references remain unresolved. |
| GPT Researcher native chief editor | 0 / 0 emitted | No supported formula emitted | Native workflow/method composition remains unsupported; this is not a zero-agent finding. |
| Current Open SWE managed agent | 0 / 0 emitted | No supported formula emitted | Actual managed constructor contract remains unsupported; no legacy entrypoint was substituted. |
| Kagent native HITL agent | 0 / 0 emitted | No supported formula emitted | Native model/tool loop remains unsupported by the constructor catalogue. |
| Open Deep Research native agents | 0 / 0 emitted | No supported formula emitted | Native supervisor/researcher graphs remain unsupported by the constructor catalogue. |

Measured totals are **7 of 7 frozen standard constructor sites**, **7 top-level definition entries**, **8 composite formulas**, **5 core-only definitions**, **2 definitions with additional structure**, and **0 complete definitions**. Six recognized scopes exit 3 under `--fail-on-incomplete`; the four native/managed scopes exit 1 with explicit unsupported/no-definition diagnostics. The seven-site denominator intentionally excludes unsupported native and managed agent architectures and therefore must not be described as full agent-detection recall across the six repositories.

### Capability, reference and boundary findings

InternAgent is the only selected public scope with a source-proved operation/substrate row. Its `track_application` function calls `APPLICATIONS.write_text(...)` at line 68; `APPLICATIONS` is a direct `pathlib.Path` derivation. Its `HumanInTheLoopMiddleware` declaration at line 88 names `track_application` and the allowed decisions. This supports the write coupling and configured gate. The retained unresolved-call-effects, tool-inventory, middleware and checkpointer diagnostics correctly prevent a complete or runtime-enforcement claim. [Pinned source](https://github.com/AldazRafa/intern-agent/blob/2df2d3c97f2820c029515d66f6aff353c97d63eb/backend/app/agents/orchestrator.py#L35-L92).

The five DeerFlow definitions have no resolved tool-capability rows. Their inventories are assembled by runtime helpers or keyword dictionaries; empty output arrays are accompanied by unresolved-inventory diagnostics. The two lead sites are alternatives, and the SDK/client are construction alternatives rather than evidence of additional concurrent agents. [Lead source](https://github.com/bytedance/deer-flow/blob/b11bcfe94a6bbb29eb21bb3b7fc15608dcdf39a5/backend/packages/harness/deerflow/agents/lead_agent/agent.py#L1371-L1547), [subagent source](https://github.com/bytedance/deer-flow/blob/b11bcfe94a6bbb29eb21bb3b7fc15608dcdf39a5/backend/packages/harness/deerflow/subagents/executor.py#L1398-L1407), [SDK source](https://github.com/bytedance/deer-flow/blob/b11bcfe94a6bbb29eb21bb3b7fc15608dcdf39a5/backend/packages/harness/deerflow/agents/factory.py#L169-L203), [client source](https://github.com/bytedance/deer-flow/blob/b11bcfe94a6bbb29eb21bb3b7fc15608dcdf39a5/backend/packages/harness/deerflow/client.py#L584-L613).

GPT Researcher retains the source names `quick_search` on the parent and `quick_search`/`deep_research` on the child, with all three statuses explicitly unresolved. There are no source-proved capability rows. Its literal child and `A_2` are recovered, the child has no external input boundary or response-only external coupling, and no default filesystem, workflow-state or general-purpose-child capabilities are invented. [Pinned source](https://github.com/assafelovic/gpt-researcher/blob/38bfe6814ef48dd9b8787b5f851a3c18236848ef/deep_agents/agent.py#L63-L89).

All four unsupported scopes retain an unknown agent-total oracle. Their empty formula output must not be converted into absent agents. The reviewed source still visibly contains native cognitive loops or the managed agent definitions; those require a different supported construction/ownership contract.

No source-proven false assertion or unlabelled heuristic coupling was identified in these eight emitted public formulas. That is a scoped manual review of the emitted content, not a claim of zero errors in all ASM analyses. The four earlier blocking failures remain archived, and the limited capability recovery remains prominent: one source-proved public operation/substrate coupling, one configured approval, one explicit delegation, and no complete public definition.

