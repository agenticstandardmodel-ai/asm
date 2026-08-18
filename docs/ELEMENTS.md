# The Element Inventory

Reproduced from Table 1 of *A Periodic Table for Agentic Systems: Structural
Identity as a Foundation for Functional Prediction* (Hinton, 2026). Twenty
candidate elements, organized by **period** (typical dependency depth) and
**group** (architectural role). See `asm.elements` for the machine-readable
form.

| Symbol | Name | Period | Group |
|---|---|---|---|
| `C_e` | Code Execution Environment | P1 Substrate-realized | Infrastructure |
| `F_s` | File System Environment | P1 Substrate-realized | Infrastructure |
| `D_b` | Structured Data Store | P1 Substrate-realized | Infrastructure |
| `E_x` | External System Interface | P1 Substrate-realized | Infrastructure |
| `R_t` | Read Operation | P2 Substrate-coupled | Operation |
| `W_t` | Write Operation | P2 Substrate-coupled | Operation |
| `L_t` | Transform Operation | P2 Substrate-coupled | Operation |
| `C_t` | Communicate Operation | P2 Substrate-coupled | Operation |
| `E_s` | Execution State | P2 Substrate-coupled | State |
| `W_s` | Workflow State | P3 Execution-scoped | State |
| `C_p` | Checkpoint State | P3 Execution-scoped | State |
| `S_s` | Session Memory | P3 Execution-scoped | Retention |
| `W_m` | Working Memory | P3 Execution-scoped | Retention |
| `E_m` | Episodic Memory | P3 Execution-scoped | Retention |
| `G_c` | Generative Cognition | P3 Execution-scoped | Cognition |
| `E_c` | Encoding Cognition | P3 Execution-scoped | Cognition |
| `P_c` | Predictive Cognition | P4 Composite-dependent | Cognition |
| `S_m` | Semantic Memory | P4 Composite-dependent | Retention |
| `P_m` | Procedural Memory | P4 Composite-dependent | Retention |
| `A_s` | Action Selection | P4 Composite-dependent | Direction |

## Operation semantics (Section 3.5)

Operations are classified by the *architectural effect the resolved
construction makes reachable* — not by the OS/transport/display primitive
used to implement it:

* **`R_t` (Read)** — obtains information from a substrate without
  intentionally changing the domain state it represents.
* **`W_t` (Write)** — intentionally creates, updates, or deletes state
  represented by the target substrate.
* **`L_t` (Transform)** — changes the representation or content available
  to the executing process without requiring mutation of a target
  substrate.
* **`C_t` (Communicate)** — transmits information outside the executing
  composite (e.g. a response channel), even when the downstream transport
  persists bytes as part of delivery.

## Why "named skills" aren't elements

A transformation skill, information skill, generation skill, or decision
skill can generally be represented as a composition of cognition, state,
action selection, and one or more operations against a substrate. Treating
skills as elements would mix primitive architectural functions with
reusable compositions of those functions — so `asm` does not model skills
as a first-class type; extractors decompose them into the twenty elements
above.
