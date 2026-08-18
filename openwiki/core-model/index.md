# Files

- [Boundary and Identity (asm.boundary, asm.identity)](boundary-and-identity.md) - How input boundaries and inter-agent delegation are represented, and how a Composite (one agent) and StructuralIdentity (a full resolved deployment closure) tie a formula and its boundaries together.
- [Element Inventory (asm.elements)](elements.md) - The 20-element candidate inventory that every structural formula and graph is built from, organized by dependency-depth period and architectural-role group.
- [Structural Formula AST and Notation (asm.formula)](formula.md) - The small literal AST (Leaf, Coupling, Gated, Containment, Bond, Formula) that records a composite's instantiated elements and required relationships, and the condensed notation it renders.
- [Graph Representation (asm.graph)](graph.md) - How StructuralGraph builds a networkx.MultiDiGraph view of a StructuralIdentity, including edge kinds, node attributes for gating/containment, query helpers, and export entry points.
