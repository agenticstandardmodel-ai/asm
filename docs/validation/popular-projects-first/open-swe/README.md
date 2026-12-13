# Open SWE / Robin: first rc2 static evaluation

The current public application is **unsupported** in this candidate: **0 correct, 0 wrong, 15 unknown** frozen structural claims. Snapshot emission exits0; self-comparison with `--fail-on-drift` is **UNKNOWN, exit3**. No policy was requested. There is no false absence, contradictory positive determination, or crash in the observed output.

The pinned main revision is `4205507f27ad29e1f48ce4a4b89e84054b3d7bef`. The actual current coding/reviewer/scout entry is `mda/agent.py:agent`; `mda/` is its own deployment project and import root. The factory is decorated with `@cached_agent(keyed_by=_inputs)` and returns `managed_deepagents.define_deep_agent(name="open-swe", ...)`. Root `langgraph.json` points to legacy read-only graphs, which were intentionally not substituted for the requested current application.

The oracle was frozen before any ASM execution, including hashes and source citations for15 source claims: constructor, context schema/input selector, sync/async children, dynamic tools, managed sandbox, skill routes/composite backend, file wrappers, state, code mode, model-call limit, browser middleware, and async-worker middleware. Its SHA-256 is `3197f5d2d2dd1da97616ae751f99ab65b28c198a66aa957d9cbf7a5c815d3546`.

The installed candidate is `agentic-structural-model==0.3.0rc2`, adapter `langchain-family/0.3.0rc2`, source-adapter SHA-256 `877480782f7ce6c536daea05f5c4bb98c17a58db4b7c021733b5b82d7811ecf0`. Python imports ASM from the isolated environment's site-packages. The source application was never imported or executed.

The output contains one unresolved entry placeholder plus configured application/host identity nodes. It reports `UNRESOLVED_FACTORY_DECORATOR`, `NO_HOST_EVIDENCE`, and `RESOLVED_FRAMEWORK_VERSIONS_NOT_OBSERVED`. It has no recognized frameworks, tools, effects, approvals, delegation relationships or formula. A configured host label does not establish host support.

The oracle records the project's Python>=3.14 requirement and missing external Managed Deep Agents path dependency. Some deeper source files use Python3.14 exception syntax; this run stopped at factory resolution and does not demonstrate compatibility with those modules. Runtime catalogs and credentials remain unavailable, so even a future declaration-level recovery would not attest a live run or an effective closed tool inventory.

## Reproduce

Provision the same candidate wheel in an isolated environment, clone the pinned repository, and preserve the archived `asm-config.json`:

```bash
ASM_PROBE_PYTHON=/path/to/rc2-env/bin/python
OPEN_SWE_CHECKOUT=/path/to/pinned-open-swe
OPEN_SWE_RESULTS=/path/to/results
"$ASM_PROBE_PYTHON" -I -m asm.cli snapshot --root "$OPEN_SWE_CHECKOUT/mda" --config "$OPEN_SWE_RESULTS/asm-config.json" --revision 4205507f27ad29e1f48ce4a4b89e84054b3d7bef > "$OPEN_SWE_RESULTS/snapshot.json"
"$ASM_PROBE_PYTHON" -I -m asm.cli compare "$OPEN_SWE_RESULTS/snapshot.json" "$OPEN_SWE_RESULTS/snapshot.json" --fail-on-drift --format json > "$OPEN_SWE_RESULTS/self-comparison.json"
```

Use the exact `--revision` argument array in `commands.json`; the commands there are the original executed arguments. Both raw stdout/stderr streams, the frozen oracle, candidate identity, scored result, source citations, and artifact hashes are retained. After the run, all oracle source hashes still matched and the public checkout remained clean. These first-run artifacts should not be overwritten by later adapter iterations.
