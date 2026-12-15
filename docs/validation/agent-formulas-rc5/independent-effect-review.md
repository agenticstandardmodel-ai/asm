# Independent review of source effects, configuration, and structural comparison

Reviewed December 14, 2026. This pass reviewed the effect/configuration
implementation separately from its author and then performed a bounded review
of structural comparison. The reviewer also implemented the closure resolver;
the closure tests below are integration checks, not a claim of independent
review of that resolver.

## Result and interpretation

The final focused checks pass. Earlier in-session counterexamples exposed
false source witnesses, false absence claims, stale configuration selection,
and two order-dependent comparison results. These findings were corrected and
retained as regressions. The machine-readable receipt records the exact tested
source hashes, test output, and final probe results:
[results](independent-effect-review-results.json) and
[test output](independent-effect-review-tests.txt).

These are focused source-analysis checks. They are not public-repository
accuracy estimates, fresh holdout results, a proof of soundness for arbitrary
Python, or observed agent executions. Target applications were neither
imported nor executed, and no model calls were made.

The first adversarial probe had 13 failed expectations and four passing
controls across 17 cases. The first retained audit-test run had ten failures
and three passes across its original 13 cases. Additional configuration
counterexamples were subsequently added. These observations describe the
developing working tree before corrective edits, not the published rc4
candidate. The initial failures are preserved in the tables below; the
receipt does not present that working tree as an immutable release baseline.

## Effect and condition findings

| Case | Initial observed behavior | Final checked behavior |
| --- | --- | --- |
| `yield TRACKER.read_text()` | Exact `R_t+F_s` witness; effect coverage marked complete | Generator body is deferred; no exact witness and an explicit unknown |
| `(target := opaque_path()) and target.read_text()` after a known Path binding | Stale receiver produced an exact read witness | Same-expression replacement taints the receiver; effect remains unknown |
| `setattr(Path, "read_text", replacement)` before a read | Patched method still produced an exact read witness | The imported Path contract is tainted; no exact read claim |
| `opaque([TRACKER])` before a read | Container escape was missed; exact read survived | Nested receiver escape is tracked; no exact read claim |
| `0 > 1 < TRACKER.write_text(...)` | Unreachable write was included | Constant comparison short-circuits; the supported slice is correctly empty |
| `assert False` before a write | Following write was treated as a source witness | Unsupported control stops subsequent effect derivation; no false witness |
| `try/finally` with an unconditional return before a write | Following write was treated as a source witness | Unsupported control remains unknown; no false fallthrough witness |
| Tool returning `TRACKER.exists()` | Complete `closed_no_external_effects=True` | `PATH_HELPER_EFFECTS_NOT_PROJECTED`; no absence claim |
| Configured-false Boolean expression containing a write-agent constructor | Both write and read alternatives were emitted | Unreachable constructor is pruned; the read alternative remains |
| Unbound Boolean construction alternatives | Both definitions lacked condition context | Alternatives carry condition context and stay separate |

The positive direct-read control retains one exact `R_t+F_s` operation. Literal
`False and ...` and `True or ...` controls continue to exclude unreachable
writes. Direct assignment to an imported Path method also remains unresolved.

For the chained-comparison case, the initial regression demanded an unknown
because comparisons had not yet been modeled. The corrected implementation
supports the literal comparison and its short-circuit. The final oracle
therefore requires an empty, complete supported slice rather than penalizing
that valid additional support. The required outcome never changed: the
unreachable write must not be claimed.

## Configuration findings

Each counterexample supplied a JSON configuration initially selecting a read
branch. The source then changed or exposed that configuration before selecting
the agent's tools.

| Mutation or escape | Initial observed behavior | Final checked behavior |
| --- | --- | --- |
| `config["write"] = True` | Stale read-only formula; complete analysis | Supplied value is invalidated; possible alternatives or unresolved inventory remain visible |
| Direct alias followed by subscript assignment | Stale read-only formula; complete analysis | Alias mutation invalidates the supplied configuration |
| `config.update(...)` or `opaque(config)` | Stale read-only formula, despite a separate initialization unknown | Configuration itself becomes unresolved; stale branch selection is prevented |
| `opaque([config])` | Nested container escape was missed | Escape is found through the container |
| `alias = config["nested"]` followed by mutation | Stale nested value; complete analysis | The alias traces back to the tracked configuration root |
| `alias = config.get("nested")` followed by mutation | Stale nested value, without configuration uncertainty | The captured subconfiguration is invalidated |
| Mutation inside an unknown `if flag` branch | Child-branch invalidation was discarded; complete read-only result | Possible branch mutation propagates to the enclosing scope |
| Nested function default `value=mutate(config)` | Evaluated header was skipped; complete read-only result | Default-expression escape invalidates the enclosing configuration |
| Nested function decorator `@mutate(config)` | Evaluated header was skipped; complete read-only result | Decorator-expression escape invalidates the enclosing configuration |

The negative controls require `SUPPLIED_CONFIGURATION_MAY_BE_MUTATED` and
unresolved inventory where the remaining constructor depends on the mutated
value. Separate conditional constructor sites remain separate definitions.
They are not merged into one agent's tool inventory. The supplied input is
retained as provenance, without being mistaken for the later effective value.

## Public-replay correction to escape handling

The first installed public replay after escape hardening exposed an
overly broad abstention. A call consuming `TRACKER.read_text()` was treated as
receiving the Path object itself. In InternAgent,
`json.loads(TRACKER.read_text())` consequently suppressed the later supported
write witness. This was a false negative introduced by the first correction,
not evidence that the write was absent.

Escape handling now distinguishes passed values and containers from the
receivers used to produce those values. A Path passed directly or inside a
container still invalidates the relevant receiver proof; passing the returned
file contents does not. The focused regression in `tests/test_agent_effects.py`
preserves both the read and subsequent write in this case. The final receipt
includes that regression. The public evaluator retains its first failed
replay separately and reruns the installed candidate; the public report owns
those repository measurements.

## Structural comparison findings

The comparison review was limited to callable grouping, ownership, gates,
delegation, and ordinary declaration/metadata reordering.

| Probe | Initial observation | Final checked result |
| --- | --- | --- |
| Two indistinguishable reads at different bond positions, with one sharing a callable with a write; reverse only metadata row order | `unknown`, but `known_structure_equal=False` and `supported_difference` from greedy positional matching | Known projection remains equal; ambiguous ownership remains unknown |
| Heuristic read with no gate annotation plus an exact gated read/write callable; reverse only formula child order | Heuristic row could consume the exact gated position, leaving the exact row unmapped | Matching is order-independent; effect/gate uncertainty remains explicit |
| Move read/write ownership between a directly entered agent and its delegated child | No false equality found | Different |
| Reverse delegation direction with the same element counts | No false equality found | Different |
| Same operation counts and same tool count, but change `[read, write] + [read]` to `[read, read] + [write]` | No false equality found | Different |
| Keep the same gate count, but move the gate from read to write | No false equality found | Different |
| Reverse independent formula children, tool records, and effect rows | No false equality found | Equivalent for the fully specified model |

Unknown effect-position ownership cannot justify an arbitrary supported
difference. The revised projection retains owned-effect descriptors and the
set of compatible structural positions, with feasibility and ambiguity
checks, rather than choosing the first coupling in source order.

## Reproduction and limits

The persisted regression cases are
[`tests/test_effect_audit_regressions.py`](../../../tests/test_effect_audit_regressions.py)
and [`tests/test_equivalence_audit.py`](../../../tests/test_equivalence_audit.py).
The receipt gives the focused test command and checks that the audited inputs
did not change during that run. The exploratory probe's final 17 results are
also included in the JSON receipt; its source patterns are recorded above and
in the corresponding regression tests.

Unmodeled helpers, arbitrary external callees, generator execution, and
unsupported control remain coverage gaps. Path metadata helpers are not
silently classified as having no external effect. Source witnesses do not
prove runtime reachability, successful I/O, effective model exposure, or
approval enforcement. Conditional predicate semantics and unexamined motifs
continue to prevent a complete agent-equivalence claim.

These counterexamples require extraction and comparison corrections. None
demonstrates a recurring architectural function that needs an additional
fundamental element.
