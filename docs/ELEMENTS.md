# The Element Inventory

Reproduced from Table 1 of *A Periodic Table for Agentic Systems: Structural
Identity as a Foundation for Functional Prediction* (Hinton, 2026).
Twenty candidate elements, organized by **period** (what has to already
exist for the element to function at all) and **group** (what the element
fundamentally does, independent of what any particular system uses it for).
See `asm.elements` for the machine-readable form.

| Symbol | Name | Period | Group |
|---|---|---|---|
| `C_e` | Code Execution Environment | P1 Substrate-realized | Infrastructure |
| `F_s` | File System Environment | P1 Substrate-realized | Infrastructure |
| `D_b` | Structured Data Store | P1 Substrate-realized | Infrastructure |
| `E_x` | External System Interface | P1 Substrate-realized | Infrastructure |
| `R_t` | Read Operation | P2 Infrastructure-dependent | Operation |
| `W_t` | Write Operation | P2 Infrastructure-dependent | Operation |
| `L_t` | Transform Operation | P2 Infrastructure-dependent | Operation |
| `C_t` | Communicate Operation | P2 Infrastructure-dependent | Operation |
| `E_s` | Execution State | P2 Infrastructure-dependent | State |
| `W_s` | Workflow State | P3 Execution-dependent | State |
| `C_p` | Checkpoint State | P3 Execution-dependent | State |
| `S_s` | Session Memory | P3 Execution-dependent | Retention |
| `W_m` | Working Memory | P3 Execution-dependent | Retention |
| `E_m` | Episodic Memory | P3 Execution-dependent | Retention |
| `G_c` | Generative Cognition | P3 Execution-dependent | Cognition |
| `E_c` | Encoding Cognition | P3 Execution-dependent | Cognition |
| `P_c` | Predictive Cognition | P4 Cognition-dependent | Cognition |
| `S_m` | Semantic Memory | P4 Cognition-dependent | Retention |
| `P_m` | Procedural Memory | P4 Cognition-dependent | Retention |
| `A_s` | Action Selection | P4 Cognition-dependent | Direction |

The paper proposes twenty elements. A documented agent pattern that cannot be
built from these elements reveals either a missing element or a flaw in an
existing one, and the notation is built to surface that correction rather
than hide it. Empirical use may also show that an existing element should be
split, merged, or reclassified.

## Operation semantics (Section 3.4)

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

## Representing skills

Describe a reusable skill through the elements that realize it. In the
Plan-and-Execute Agent (Section 5.6), action selection (`A_s`) connects to
generative cognition (`G_c`) to route execution between planned steps.
