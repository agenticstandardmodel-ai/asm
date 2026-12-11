Self-contained regression fixture shaped like the CopilotKit LangGraph Python
starter (github.com/CopilotKit/with-langgraph-python, apps/agent, checked at
commit 96420ecf2385584f95ff530004d535908dd434f6). The code here is written for
ASM's tests and is not copied from that project. It keeps the same wiring:
direct imports from a `src/` namespace package, a literal tool list unpacked
with `*`, and a custom middleware entry. These files are static analysis
inputs; do not run them.
