"""
asm — Agentic Structural Model
================================

A library for deriving *structural identity* from agentic system
implementations, following:

    Andrew Hinton, PhD. "A Periodic Table for Agentic Systems: Structural
    Identity as a Foundation for Functional Prediction." August 2026.

Structural identity represents the architectural elements, couplings,
containment, gates, and boundary surfaces present in a resolved agent
deployment — independent of the framework used to build it. This package
provides:

* :mod:`asm.elements` — the twenty-element candidate inventory (symbol,
  name, period/dependency-depth, group).
* :mod:`asm.formula` — a structural-formula AST (bonds, operation/substrate
  couplings, containment scopes, coupling motifs) plus a notation serializer matching
  the paper's condensed notation, e.g.::

      E_s-(G_c·W_m·(R_t+E_x)·(C_t+E_x))

* :mod:`asm.graph` — a graph representation of the same structural
  identity (built on ``networkx``), since "the same structural identity
  can be visualized as a graph, and a programmatic extractor may naturally
  store the representation that way."
* :mod:`asm.boundary` — input boundaries (``I_k -> X``) and delegation
  relationships (``A_i --A_2--> A_j``) between agent composites.
* :mod:`asm.identity` — :class:`~asm.identity.StructuralIdentity`, a full
  deployment closure: one or more composites plus delegation edges.
* :mod:`asm.requirements` — declared governance requirements (e.g. "no
  write coupling") evaluated against a derived identity, and a
  declared-vs-effective diff.
* :mod:`asm.extraction` — static (AST-based) extractors that derive
  structural identity from Python agent source code, including an adapter
  for LangChain ``@tool`` functions and the LangChain ``deepagents``
  harness (``create_deep_agent``, ``subagents``, ``interrupt_on``,
  sandbox backends).
* :mod:`asm.render` — notation, Mermaid, and Graphviz DOT renderers.
* :mod:`asm.agents` — source definitions and per-agent formulas, without
  requiring full-application construction or host evidence.

The goal is framework independence: any LangChain-family agent
implementation (or, via the extension points in :mod:`asm.extraction`,
any other framework) should be reducible to the same twenty-element
vocabulary and comparable structural formula.
"""

from asm.elements import Element, ELEMENTS, Group, Period
from asm.formula import (
    Formula,
    Bond,
    Coupling,
    Motifs,
    Containment,
    Gated,
    Leaf,
)
from asm.boundary import InputBoundary, Delegation
from asm.identity import Composite, StructuralIdentity
from asm.coverage import Diagnostic
from asm.graph import StructuralGraph

__all__ = [
    "Element",
    "ELEMENTS",
    "Group",
    "Period",
    "Formula",
    "Bond",
    "Coupling",
    "Motifs",
    "Containment",
    "Gated",
    "Leaf",
    "InputBoundary",
    "Delegation",
    "Composite",
    "StructuralIdentity",
    "Diagnostic",
    "StructuralGraph",
]

__version__ = "0.3.0rc5"

from asm.agents import AgentAnalysis, AgentDefinition, analyze_agents

__all__ += ["AgentAnalysis", "AgentDefinition", "analyze_agents"]

from asm.equivalence import StructuralComparison, compare_agent_structures

__all__ += ["StructuralComparison", "compare_agent_structures"]
