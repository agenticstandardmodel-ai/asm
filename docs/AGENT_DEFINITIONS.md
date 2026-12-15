# Agent definitions and formulas

The primary unit of ASM analysis is an agent: its cognitive core, operations,
substrates, retention, boundaries and delegation. An application can contain
several agents, several alternative definitions of the same role, and ordinary
software that is not an agent.

The **0.3.0rc4 candidate** adds `asm agents` and `analyze_agents()` to analyze
agent definitions directly. A factory's required configuration, a missing UI,
or an unconfigured host does not erase a recognized agent core. Formula coverage
still records unresolved tool bindings, middleware and other structural fields.

## Analyze a source file

From this candidate checkout:

```bash
python -m pip install .
asm agents examples/agent_definitions.py
asm agents examples/agent_definitions.py --format json > agents.json
```

The input is a Python file, with an optional source root for local imports.
ASM reads source without importing the target, installing its framework,
calling its factories or invoking a model. Factories and methods can have
required arguments. Arguments whose values depend on the caller remain unknown.

```bash
asm agents path/to/agent.py --root path/to/source
asm agents path/to/agent.py --root path/to/source --select build_agent
```

Qualified constructors currently recognized are LangChain `create_agent`,
LangGraph `create_react_agent`, and standard Deep Agents `create_deep_agent`,
including their supported factory-module exports. A similarly named local
function does not establish a framework contract. Native `StateGraph` actions
and Managed Deep Agents `define_deep_agent` need separate agent-core analysis;
this command does not infer cognition from an `Agent` class name or a graph node.

## Definitions, alternatives and children

Each recognized constructor call has an ID containing its relative file path,
lexical function or class scope, and a constructor ordinal. Multiple call sites
in a conditional factory remain separate definitions. They are not merged into
an invented agent with the union of their tools.

These are **source definitions, not a count of deployed agent instances**.
Runtime reachability is `not_assessed`. Decorated and parameterized functions
are inspected as definitions; their decorators and runtime arguments are not
executed. A public SDK factory and an embedded-client factory can be alternative
ways to build the same agent role.

A resolved literal Deep Agents child specification appears as a separate
composite inside the parent's `identity`, with the existing `A_2` relationship.
It is not an additional top-level constructor definition. The child returns
through delegation; ASM does not add an independent external response coupling
solely because it is a child agent.

## Read completeness and formula content separately

| Output | Meaning |
| --- | --- |
| `definitions` | Recognized source constructor definitions in the selected file |
| `identity.composites` | Agent formulas, including resolved literal children |
| `identity.delegations` | Supported relationships between those composites |
| `formula_status` | Whether the formula is only a generic core, has additional partial structure, or has additional resolved structure |
| `identity.coverage.complete` | No unresolved or unmodeled source fields recognized by this analysis |
| `evidence` and `coverage` | Source witnesses and the areas they do or do not establish |
| `runtime_reachability` | Always `not_assessed` in this source-definition analysis |

A complete, explicitly empty tool declaration can still have a `core_only`
formula. Conversely, a partial formula can already identify a useful write
coupling or approval configuration. Neither a nonempty formula nor successful
JSON generation establishes comprehensive capability coverage.

The core is constructed with the existing ASM elements and formula AST.
Supported operation/substrate couplings, configured gates and delegation extend
that core. Unknown fields stay in diagnostics rather than being represented as
empty inventories. Standard framework response conventions are not observations
of runtime communication. A configured gate is not evidence of enforcement.

The new identities use `kind="declared"`. They include explicit configured
gates and the documented constructor-model convention for parent response.
Default Deep Agents workflow state and operation inventories require supported
harness/profile evidence. These identities are not byte-equivalent to the older
`extract --declared` projection, which deliberately suppresses gates and harness
terms for its same-source comparison. Classification based only on names or
docstrings requires review; it is not a directly proved operation or substrate.

Deep Agents' effective defaults can depend on its version, model profile and
middleware. A backend kind alone does not establish that every default read,
write or execution tool is exposed. The new analysis preserves those gaps rather
than copying the legacy extractor's blanket default-tool assumptions.

## Python API

```python
from asm import analyze_agents
from asm.graph import StructuralGraph

analysis = analyze_agents("path/to/agent.py", root="path/to/source")
for definition in analysis.definitions:
    print(definition.id, definition.to_dict()["formula_status"])
    for composite in definition.identity:
        print(composite.name, composite.notation())
    for diagnostic in definition.identity.diagnostics:
        print(diagnostic.location, diagnostic.reason)

# Select one constructor definition for the existing ASM drawing model.
selected = analyze_agents(
    "path/to/agent.py", root="path/to/source", select="build_agent"
)
if len(selected.definitions) == 1:
    graph = StructuralGraph.from_identity(selected.definitions[0].identity)
    print(graph.to_mermaid())

report = analysis.to_dict()
assert report["scope"] == "agent_definitions"
```

The JSON report has schema version `1`. Selection accepts an exact definition
ID or lexical scope. An ambiguous scope can select several alternatives; use an
exact ID to choose one. A missing selection raises `ValueError`. No recognized
constructor returns an empty analysis with diagnostics, not a fabricated formula.

## Draw the formula

```bash
asm agents examples/agent_definitions.py --select build_writer --format mermaid
asm agents examples/agent_definitions.py --select build_writer --format dot > writer.dot
```

The command reuses `StructuralGraph`, the original element inventory, boundary
notation and renderers. It requires exactly one top-level definition for a
drawing, which can contain several child composites. Coverage goes to stderr;
retain JSON alongside a drawing so unresolved structure remains visible.

## Exit codes

| Result | Exit code |
| --- | ---: |
| At least one definition; default advisory analysis | 0 |
| `--fail-on-incomplete` and unresolved source structure | 3 |
| No recognized definition, missing selection, unreadable source or invalid drawing selection | 1 |
| Invalid command-line arguments | 2 |

Use `--fail-on-incomplete` when incomplete formula coverage should block a
pipeline. An exit 0 is not a safety or runtime-behavior certificate.

## Relationship to the other commands

| Command | Question answered |
| --- | --- |
| `asm agents` | Which supported agent definitions are here, and what formula can be derived for each? |
| `asm extract` / `asm diff` | What does the legacy first-matching adapter derive, and how do its declared/effective views differ? |
| `asm snapshot` / `asm compare` | What supported application relationships and separately supplied evidence can be compared across configured revisions? |

The legacy commands retain their behavior for compatibility. Application
snapshots retain strict entrypoint semantics. The agent command supplies a
different analysis scope, so application host evidence is not a prerequisite
for an agent formula. See the [agent-level evaluation](AGENT_FORMULA_EVALUATION.md)
for measured coverage and remaining capability-resolution work.
