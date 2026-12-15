# Independent native agent review

Reviewed December 14, 2026. This review examined the bounded native recognition
contract, its source witnesses, adversarial variants of the controlled feedback
fixture, and the pinned kagent/Open Deep Research source cases. The reviewer did
not implement the original native recognizer. Findings were reproduced before
the native implementation author supplied fixes, and the reviewer reran the
focused checks independently afterward.

No target application Python was imported or executed. No model calls were made.
These checks use the source checkout; the
[milestone's installed-wheel replay](../../AGENT_FORMULA_MILESTONE.md) is a
separate validation record.

## Initial findings and final disposition

The first run of `tests/test_native_audit.py` produced **6 failures and 3 passing
controls**. The failures were retained as regression cases, rather than removed
or changed to accept the old behavior.

| Case | Initial behavior | Required behavior and implemented correction | Final check |
| --- | --- | --- | --- |
| State/model field renamed to `history`, `ToolNode` left at its default | One native formula with owned `inspect_file`, although the channels differ | Enforce the default `messages` key; recover the alternate channel only when `messages_key="history"` is explicit | Pass |
| Update dictionary has `"messages": [response]` followed by `"messages": []` | Discarded value incorrectly proved a model/state round trip | Apply the effective final dictionary entry; no native core from a discarded response | Pass |
| Returned update uses `[response] if False else []` | Statically dead response incorrectly proved a round trip | Prune the known dead expression branch | Pass |
| Custom dispatch map is changed with `TOOL_MAP["inspect_file"] = replacement` | Original callable and its exact read remained owned | Keep the recognized cognitive core partial; invalidate executable ownership and omit the unsupported read | Pass |
| Tool invocation is replaced with `inspect_file.invoke = replacement` | Original source read remained owned | Include executable callable objects in mutation guards; preserve an explicit unresolved inventory | Pass |
| Valid `add_edge(...); compile()` on one line | No native formula because ordering used only line numbers | Use complete source positions, preserving the edge before compilation while excluding an edge after it | Pass |

Positive controls retain the response when it is the effective final dictionary
entry or live conditional branch. A same-line edge added after compilation still
does not establish the compiled feedback path. The
[official ToolNode reference](https://reference.langchain.com/python/langgraph.prebuilt/tool_node/ToolNode)
confirms that the default message key is `messages`, and that the selected key
also carries the returned tool messages.

The complete initial failing test identifiers were:

```text
test_toolnode_default_message_channel_cannot_prove_a_history_roundtrip
test_discarded_model_response_cannot_establish_a_state_roundtrip[{"messages": [response], "messages": []}]
test_discarded_model_response_cannot_establish_a_state_roundtrip[{"messages": [response] if False else []}]
test_mutated_dispatch_or_callable_invalidates_executable_tool_ownership[source0-TOOL_MAP["inspect_file"] = replacement]
test_mutated_dispatch_or_callable_invalidates_executable_tool_ownership[source1-inspect_file.invoke = replacement]
test_same_line_edge_before_compile_preserves_native_feedback
6 failed, 3 passed in 0.70s
```

Independent final verification:

```text
.venv/bin/python -m pytest -q tests/test_native_audit.py tests/test_native_agents.py
43 passed in 1.52s
```

These counts validate the supported extraction and abstention cases. They are
not a source-analysis accuracy rate, a complete LangGraph coverage claim, or an
empirical validation of the twenty-element ontology.

## Pinned public source checks

Manual source inspection preceded the final analysis replay. Source hashes
matched the existing manifest. Every evidence reference in the three emitted
native definitions resolved to a returned witness, and every source witness's
SHA-256 matched the corresponding inspected file.

| Pinned scope | Expected underlying source definitions | Final emitted formulas | Ownership and remaining coverage |
| --- | ---: | ---: | --- |
| [kagent HITL graph](https://github.com/kagent-dev/kagent/blob/872e745269ff53717c0811b9cb9b19b9dc469a2f/python/samples/langgraph/hitl-tools/hitl_tools/agent.py), graph at line 167 | 1 | 1 | `get_time` and `delete_file` are bound through the literal custom dispatcher. `delete_file` only formats a demonstration response, so no filesystem write is emitted. Time-read classification remains heuristic; approval enforcement and checkpoint semantics remain unknown |
| [Open Deep Research supervisor](https://github.com/langchain-ai/open_deep_research/blob/1b7d2e80db9faa586165c60e09096dbbfd483a64/src/open_deep_research/deep_researcher.py), graph at line 353 | 1 | 1 | Cognition, same-field state update and returned `Command` feedback routes are supported. Executable ownership for manually dispatched schemas remains unresolved |
| Same pinned source, researcher graph at line 589 | 1 | 1 | Cognition and tool-feedback structure are supported; configuration/MCP-dependent executable inventory remains unresolved |
| Same pinned source, outer workflow at line 701 | No additional native agent justified by this contract | 0 additional | Utility model calls and registration of a compiled child do not independently establish another native cognitive agent |

The supervisor's call to `researcher_subgraph` is retained as an unresolved
late-bound delegation candidate. No native `A_2` relationship is asserted by
this replay. The kagent interruption is retained as an approval candidate,
without a fabricated `[gated]` motif. All three recovered native definitions
remain incomplete and use `kind="declared"` with runtime reachability unassessed.

Machine-readable results, formulas, source hashes, evidence checks and remaining
coverage reasons are in
[independent-native-review-results.json](independent-native-review-results.json).

## Review limits

The review is bounded to the recognized contract and the six defects above.
Arbitrary model factories, method-based cognition, unsupported routing and
middleware, full control-flow feasibility, managed-agent construction and
runtime enforcement remain outside it. The repeated public sources are
development/regression cases, not untouched holdouts. Successful recognition
does not establish complete callable/effect recovery, and an abstention does
not establish that the source contains no agents.
