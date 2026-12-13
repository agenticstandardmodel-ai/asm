# AI Hedge Fund blind source challenge

The selected current-main Python application uses LangChain chat-model clients inside a custom Fund/advance pipeline. It is not a native LangGraph or create_agent application. The tested entry is the documented full `aihf` CLI entry, `hedge_fund/run.py:main`.

The manually frozen oracle contains 13 source-reachable structural claims with file hashes, line evidence, and branch conditions. The first ASM run followed that freeze. No analyzer changes were made for this application.

Installed wheel 0.3.0rc2 returned a valid snapshot (exit 0) containing one unresolved component, no recovered facts, and no theoretical formula. `FACTORY_RETURN_NOT_UNCONDITIONAL` reports the unsupported dispatcher shape. Self-comparison with `--fail-on-drift` returned UNKNOWN (exit 3), despite identical fingerprints.

Score: 0 correct, 0 wrong, 13 unknown; 0 of 1 application constructions recognized. No crash or false passing blocking comparison was observed. This measures an unsupported boundary and does not establish runtime correctness, safety, or performance. No target code, provider calls, paper execution, or application file writes were performed.

TradingAgents current main was excluded separately before any ASM run because it has migrated to TypeScript with Vercel AI SDK. Its language/framework exclusion is not a scored failure or a reason to substitute an old Python revision as current.
