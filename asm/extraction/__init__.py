"""
Static (AST-based) extraction of structural identity from Python agent
source code.

The entry points most callers want are :func:`extract` (the *effective*
structural identity — resolving harness-supplied capabilities the way
Section 6 of the paper does for the Deep Agents vacation-planning example)
and :func:`extract_declared` (the identity recoverable from the explicit
``tools=[...]`` lists alone, i.e. what a reviewer limited to the local
declaration would see). Comparing the two is exactly the "declared vs.
effective" drift check the paper motivates in Sections 1 and 5.6.

::

    from asm.extraction import extract, extract_declared
    from asm import requirements

    effective = extract("agent.py")
    declared = extract_declared("agent.py")
    for report in requirements.diff(declared, effective):
        print(report)

This module ships two adapters out of the box:

* :class:`~asm.extraction.adapters.deepagents.DeepAgentsAdapter` — recognizes
  ``create_deep_agent(...)`` and derives the harness-supplied workflow
  state, file-system couplings, sandbox containment, ``interrupt_on``
  gates, and sub-agent delegation described in Section 6.
* :class:`~asm.extraction.adapters.langchain_generic.LangChainToolAgentAdapter`
  — a framework-independent fallback for any construction that decorates
  functions with ``@tool`` and passes them to an agent/executor
  constructor (``AgentExecutor``, ``create_react_agent``, a LangGraph
  supervisor, etc.).

New frameworks are added by subclassing
:class:`~asm.extraction.adapters.base.Adapter` and registering it in
:data:`asm.extraction.resolver.ADAPTERS` — extraction does not require
importing or executing the target framework itself, only its source.
"""

from asm.extraction.resolver import extract, extract_declared, extract_from_source

__all__ = ["extract", "extract_declared", "extract_from_source"]
