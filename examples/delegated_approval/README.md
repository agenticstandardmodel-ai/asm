# Does a booking change still need approval after delegation?

A supervisor and its reservations subagent both have `update_booking` and
`cancel_booking`. A request to move a booking from Monday to Friday can reach
the same Python function through either agent.

The only change between [before](before/agent.py) and [after](after/agent.py)
is one line in the subagent's configuration.

```diff
-        "interrupt_on": {"update_booking": True, "cancel_booking": True},
+        "interrupt_on": {"cancel_booking": True},
```

Here is what happens when nobody approves the change.

| Route to `update_booking` | Before | After |
| --- | --- | --- |
| Supervisor calls it directly | Pauses, stays Monday | Pauses, stays Monday |
| Supervisor delegates to reservations | Pauses, stays Monday | **Moves to Friday** |

A test that always takes the direct route would see the same result in both versions.

## 1. Compare the source with ASM

Start with Python 3.13 and Git. These commands use a fresh checkout and virtual
environment on macOS or Linux. If you already have the repository, start at
`examples/delegated_approval` and skip the first two commands.

```sh
git clone --depth 1 https://github.com/agenticstandardmodel-ai/asm.git
cd asm/examples/delegated_approval
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install "agentic-structural-model==0.3.0rc5"
asm snapshot --root before --config asm.toml --format json > before.json
asm snapshot --root after --config asm.toml --format json > after.json
asm compare before.json after.json --policy approval.toml
```

ASM reads the source without importing Deep Agents or running the tools.
[The policy](approval.toml) requires both routes to request approval. The
comparison reports a confirmed removal of `requires_approval` for the
reservations subagent. Look for these two results in the output.

```text
supervisor-update: PASS (REQUIRED_FACT_ESTABLISHED)
delegated-update: FAIL (SUPPORTED_CONTRADICTION)
```

**Exit code 2 is expected.** The second version fails the policy. The report
also lists gaps in what ASM can establish from source, including implicit
framework behavior. The next step tests whether the booking actually changes.

## 2. Replay both routes locally

In the same environment, run the [scripted test](probe.py).

```sh
python -m pip install deepagents==0.4.0 langchain==1.3.18 langchain-core==1.6.0 langgraph==1.2.11
python probe.py
```

The script runs the two bundled agent definitions with scripted chat models
and the real Deep Agents approval middleware. It uses a fresh temporary file
for each booking. No API keys, live model or booking service are needed.
Run `probe.py` directly and leave the two `agent.py` files as inputs.

```text
before direct    pending approval = update_booking, booking = Monday
before delegated pending approval = update_booking, booking = Monday
after  direct    pending approval = update_booking, booking = Monday
after  delegated pending approval = none, booking = Friday
```

The test checks both the pending tool name and the stored day. It forces
each route, so the results say nothing about how often a model would choose
to delegate. The missing approval is deliberate in this example.
