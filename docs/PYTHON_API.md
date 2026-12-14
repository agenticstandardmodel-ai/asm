# Python API guide

The **0.3.0rc5 candidate** provides `from asm import analyze_agents`. It returns an
`AgentAnalysis` with separate `AgentDefinition` entries, each containing an
ordinary ASM `StructuralIdentity`. Required factory arguments remain unresolved
source inputs while supported core, tools and literal children can still be
represented. Optional `bindings=` supplies a literal configuration for one
`select=` factory or method. `from asm import compare_agent_structures` compares
supported architecture independently of source provenance and keeps incomplete
equivalence unknown. See [the agent-definition API](AGENT_DEFINITIONS.md#python-api).

The 0.3 candidate additionally exposes `snapshot`, `project_identity`, and
`project_graph` from `asm.snapshot`. The first returns a versioned application
report; the other two project its supported source findings through the existing
ASM formula, boundary, and drawing models. See the
[application snapshot guide](APPLICATION_SNAPSHOTS.md#application-graph-and-asm-structural-projection)
for the distinction between an application graph fingerprint and theoretical
structural identity.

The API below is available in `agentic-structural-model==0.2.0`. Install the package and save `my_agent.py` from [Getting started](GETTING_STARTED.md). The scripts here run with ASM alone and never import that agent file.

## Extract, inspect, and export

Save as `inspect_my_agent.py` beside `my_agent.py`, then run `python inspect_my_agent.py`:

```python
import json
from pathlib import Path

from asm.extraction import extract, extract_declared
from asm.graph import StructuralGraph
from asm.requirements import diff

source = str(Path(__file__).with_name("my_agent.py"))
effective = extract(source)
declared = extract_declared(source)
print(effective.summary())

for report in diff(declared, effective):
    print(report)

for composite in effective:
    print(composite.name, composite.notation())
    for diagnostic in composite.metadata.get("review", []):
        print("NEEDS REVIEW:", diagnostic)

Path("identity.json").write_text(
    json.dumps(effective.to_dict(), indent=2), encoding="utf-8"
)
graph = StructuralGraph.from_identity(effective)
Path("graph.mmd").write_text(graph.to_mermaid(), encoding="utf-8")
Path("graph.dot").write_text(graph.to_dot(), encoding="utf-8")
print("Graph nodes:", graph.g.number_of_nodes())
```

Exports are written to the working directory. `graph.g` is a NetworkX `MultiDiGraph`. Graphs include recognized input boundaries and delegation; the drift report does not compare those relationships.

| Entry point | Result and behavior |
| --- | --- |
| `extract(path_or_code, adapters=None)` | Effective `StructuralIdentity` from a path string or Python source string |
| `extract_declared(path_or_code, adapters=None)` | Same-source declared-tool baseline |
| `extract_from_source(path_or_code, declared_only=False, adapters=None)` | Shared entry point with explicit mode and optional adapter list |
| `identity.composites` / `identity[name]` | Named `Composite` objects; iterating the identity yields composites |
| `composite.notation()` | Rendered formula string |
| `identity.summary()` / `identity.to_dict()` | Text summary / JSON-compatible dictionary |
| `diff(declared, effective)` | Sorted list of `DriftReport` objects, one per name in either identity |
| `StructuralGraph.from_identity(identity)` | Graph wrapper with `to_mermaid()`, `to_dot()`, and `.g` |

Pass `str(path)` for a `pathlib.Path`. The resolver expects a string and decides whether it is an existing path or raw source; a missing path is treated as source text. For source that might be mistaken for a path, supply multiline text. Check file existence in your application. Unsupported source raises `ValueError`; invalid Python can raise `SyntaxError`, and I/O or malformed configurations can raise other exceptions.

To analyze source already in memory:

```python
from pathlib import Path
from asm.extraction import extract_from_source

source = Path("my_agent.py").read_text(encoding="utf-8")
identity = extract_from_source(source)
print(identity.summary())
```

This identity has no file provenance in `.source`. Do not use `exec()` or import the target agent to prepare input. Custom adapters can be passed as a nonempty list; the first matching adapter wins. See [the adapter contract](EXTENDING.md).

## Check coverage

`extract()` and `extract_declared()` accept `root=` to set the project source root used for local imports. Every `StructuralIdentity` has `.diagnostics`, a list of `Diagnostic` values (`kind`, `composite`, `subject`, `expression`, `reason`, `file`, `line`), and a Boolean `.complete` property.

```python
from asm.extraction import extract

identity = extract("my_agent.py")
if not identity.complete:
    for d in identity.diagnostics:
        print(d.kind, d.subject, d.expression, d.location, d.reason)
for tool in identity["agent"].metadata.get("tools", []):
    print(tool["name"], tool["definition"], tool["call_site"])
```

`kind` is `unresolved` for a reference that should contribute structure but could not be traced, and `unmodeled` for a recognized entry whose effect ASM does not model, such as custom middleware. The formula covers the analyzed portion only while either kind is present.

## Interpret drift reports

A `DriftReport` has `composite`, `added_elements`, `removed_elements`, `declared_formula`, `effective_formula`, `diagnostics`, a Boolean `.drifted` property, and a Boolean `.complete` property. Drift and coverage are independent, so one report can show an observed change and an incomplete analysis at the same time. `to_dict()` returns both. Missing composites use `"(absent)"` for that view's formula. The report is drifted if either symbol list is nonempty **or** the rendered formulas differ.

The comparison is not semantic equivalence: reordering formula terms can count as drift. It omits input boundaries, delegation, metadata, service identity, and credentials. `extract_declared()` also uses adapter conventions (for example, the generic LangChain response channel); it is not a literal transcription of a tool list.

## Compare an independent declaration

For a registry or architecture review, author the baseline separately from the source being inspected. This complete script represents an approved read-only agent and compares it with the `my_agent.py` quickstart:

```python
from asm.boundary import InputBoundary
from asm.formula import Bond, Coupling, Formula, Leaf
from asm.identity import Composite, StructuralIdentity
from asm.extraction import extract
from asm.requirements import diff

declared = StructuralIdentity(kind="declared")
declared.add(Composite(
    name="agent",
    formula=Formula(Bond(Leaf("E_s"), (
        Leaf("G_c"), Leaf("W_m"),
        Coupling("R_t", "E_x"), Coupling("C_t", "E_x"),
    ))),
    input_boundaries=[InputBoundary()],
))
effective = extract("my_agent.py")
reports = diff(declared, effective)
for report in reports:
    print(report)

# diff() covers formulas; compare these other relationships explicitly.
boundaries_match = {
    c.name: [b.notation() for b in c.input_boundaries] for c in declared
} == {
    c.name: [b.notation() for b in c.input_boundaries] for c in effective
}
delegations_match = declared.delegations == effective.delegations
needs_review = any(c.metadata.get("review") for c in effective)
failed = (
    any(r.drifted for r in reports)
    or not boundaries_match
    or not delegations_match
    or needs_review
)
raise SystemExit(1 if failed else 0)
```

The comparison exits 0 for the original quickstart and 1 after its gate-only modification. Keep composite names aligned: the generic adapter uses `agent`; Deep Agents uses `main-agent` and supported subagent names. Preserve an independently approved baseline instead of automatically replacing it with each extraction. This simple example compares boundary/delegation lists in order, not as semantic graphs. Map any external registry format to ASM yourself; there is no automatic registry reader, formula-string parser, or JSON-to-identity loader in this API.

## Evaluate structural requirements

Requirements describe conditions on the derived formula. They are separate from drift. Run this after saving the original quickstart:

```python
from asm.extraction import extract
from asm.requirements import Contained, Gate, NoCoupling, evaluate_all

identity = extract("my_agent.py")
results = evaluate_all(identity, [
    NoCoupling("W_t"),                 # no write coupling on any substrate
    Gate("W_t", "E_x"),               # any external writes must be gated
    Contained("L_t", scope="sandbox"), # any transform coupling must be sandboxed
])
for result in results:
    print(result)

needs_review = any(c.metadata.get("review") for c in identity)
raise SystemExit(1 if needs_review or any(not r.satisfied for r in results) else 0)
```

`evaluate_all()` evaluates every requirement against every composite and returns `RequirementResult` values (`requirement`, `composite`, `satisfied`, `detail`, `incomplete`). `incomplete` is true when the composite has diagnostics, since a tool ASM could not resolve cannot fail a check. You can check one composite with `Gate("W_t", "E_x").evaluate(identity["agent"])`.

The minimal fixture passes all three checks. `Gate` and `Contained` also pass when **no matching operation exists**; they do not require that a write or transform be present. For the vacation fixture, a no-write rule fails because filesystem and domain writes are represented. Requirements evaluate recognized structure, not permissions, actual effects, or whether approval/isolation works at runtime. Unresolved capabilities can therefore lead to misleading passes. Read [limitations](LIMITATIONS.md).
