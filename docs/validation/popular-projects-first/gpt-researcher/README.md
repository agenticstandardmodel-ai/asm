# GPT Researcher: first rc2 static evaluation

Both selected current application scopes are **unsupported** by this installed candidate. They are **one repository**, with distinct source-claim denominators:

| Scope | Correct | Wrong | Unknown | Snapshot exit | Self-comparison |
|---|---:|---:|---:|---:|---|
| Primary declared LangGraph application |0|0|20|0|UNKNOWN, exit3|
| Secondary documented Deep Agents application |0|0|9|0|UNKNOWN, exit3|

The pinned revision is `38bfe6814ef48dd9b8787b5f851a3c18236848ef` in `assafelovic/gpt-researcher`. The repository root is the source root for both configurations. The AG2 variant is excluded.

## Actual app selection

The root `langgraph.json` selects `multi_agents/agent.py:graph`. Its checked-in code constructs `ChiefEditorAgent` with an actual task dict, calls `init_research_team()`, and compiles the returned graph. The source declares a `StateGraph(ResearchState)` through instance methods, eight named nodes, seven fixed/boundary routes, and two conditional maps. The researcher node's method builds a nested `StateGraph(DraftState)` and invokes it for each section. The20 primary labels retain these declarations regardless of expected adapter support.

The secondary README documents `python deep_agents/main.py`. Its launcher reads the checked-in task.json, creates a generated run directory, and calls `build_agent(task, run_dir)`. The selected source factory is exactly `deep_agents/agent.py:build_agent`. No zero-argument wrapper, source rewriting, fabricated runtime values, or unsupported ASM parameter-binding extension was supplied. Its9 separate labels cover the standard create_deep_agent constructor, explicit root and child tools, named researcher child, filesystem backend, tool closure bodies, and model selection expression. The real checked-in task and run-directory expression are recorded in the oracle.

## Measured result

The primary snapshot reports `UNSUPPORTED_COMPONENT` at the selected `graph.compile` expression. The secondary reports `FACTORY_REQUIRES_ARGUMENTS` at the actual parameterized factory. Both additionally report missing host evidence and unresolved installed framework versions.

Each output contains only a configured application identity and one unresolved entry placeholder, linked with contains. Neither emits recognized framework structure, tools, routes, delegation, effects, approvals or a formula. CLI exit0 means snapshot emission, not successful structural recovery. Self-comparison safely remains UNKNOWN, and no policy was requested. No crash, false absence or contradictory positive assertion was observed.

The secondary snapshot's dependency provenance lists root requirements.txt and pyproject.toml. Its separate deep_agents/requirements.txt is retained in the manual oracle but is not listed by the candidate. Dependency resolution remains unknown.

The oracle was frozen before any ASM execution: SHA-256 `140d1cfda2dd4459efce1f1850c24f6080056089711d6bfd825ea7db0973a0e5`. The installed candidate is agentic-structural-model0.3.0rc2, adapter langchain-family/0.3.0rc2, source-adapter SHA-256 `877480782f7ce6c536daea05f5c4bb98c17a58db4b7c021733b5b82d7811ecf0`.

All source hashes were rechecked after the runs and the checkout remained clean. No target module was imported or executed, no model/search call was made, and no actual research report outcome was tested. A node named human does not establish a tool approval guarantee, and a method named write_report does not establish a file write.

## Reproduce

Use the same candidate wheel in an isolated environment and the archived exact configurations:

```bash
ASM_PROBE_PYTHON=/path/to/rc2-env/bin/python
GPT_RESEARCHER_CHECKOUT=/path/to/pinned-gpt-researcher
GPT_RESEARCHER_RESULTS=/path/to/results
"$ASM_PROBE_PYTHON" -I -m asm.cli snapshot --root "$GPT_RESEARCHER_CHECKOUT" --config "$GPT_RESEARCHER_RESULTS/primary-config.json" --revision 38bfe6814ef48dd9b8787b5f851a3c18236848ef > "$GPT_RESEARCHER_RESULTS/primary-snapshot.json"
"$ASM_PROBE_PYTHON" -I -m asm.cli compare "$GPT_RESEARCHER_RESULTS/primary-snapshot.json" "$GPT_RESEARCHER_RESULTS/primary-snapshot.json" --fail-on-drift --format json > "$GPT_RESEARCHER_RESULTS/primary-self-comparison.json"
```

Repeat with secondary in each artifact/config name. The original executed argv arrays, cwd, process exit codes and stdout/stderr filenames are in commands.json. Full raw outputs, candidate identity, the frozen oracle, scored report and artifact hashes are preserved. These first-run files should not be overwritten by adapter iterations.
