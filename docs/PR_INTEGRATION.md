# Use ASM as an application PR check

Start with the [application snapshot guide](APPLICATION_SNAPSHOTS.md). The
repository's own CI runs regression tests, installed-wheel acceptance, and pinned
local framework protocols. This document describes checking another application's
base and candidate revisions.

## Keep the analyzer and policy trusted

Install a reviewed ASM wheel into a separate environment. Until 0.3 is published,
use the reviewed candidate wheel built by this repository; do not substitute
0.2, which does not contain the new commands. Pin the analyzer version for both
snapshots. Do not install or import the candidate application merely to inspect it.

Prepare the base and candidate source checkouts as read-only inputs. Select the
same logical app, component IDs and profile. Obtain the policy from the base
revision or separately protected CI configuration. Do not evaluate a policy that
the candidate PR is allowed to weaken. If entry paths moved, review the candidate
selection configuration as part of the change; target-mapping changes invalidate
old observation evidence through the required configuration digest.

```bash
asm snapshot --root base-worktree --config base-worktree/asm.toml > base.json
asm snapshot --root head-worktree --config head-worktree/asm.toml > head.json
asm compare base.json head.json --policy base-worktree/asm-policy.toml --format json > comparison.json
```

Static mode needs no target dependencies or model credentials. Store the three
JSON reports as CI artifacts; they retain source locators, independent checks and
coverage gaps. Run `asm compare` without `--format json` for a readable summary.

## Advisory rollout and blocking requirements

Initially collect the report and preserve its exit code without making it a
required branch check. Review the named findings and coverage against known
changes. Once required patterns and evidence producers are validated, make the
command's exit code blocking. Exit 2 means a confirmed violation; exit 3 means a
required determination remains unknown. Neither should be displayed as success.

Without a policy or `--fail-on-drift`, exit 0 is only successful advisory analysis.
It is not a safety verdict. `--fail-on-drift` can block architectural differences
even when those differences improve protection, so use it only when all drift
requires review. Policies describe required facts more precisely.

## Add observed requirements deliberately

Source configuration cannot prove that a UI presented a request, a host returned
the matching decision, or an application record persisted. A trusted test stage
can generate a sanitized `controlled_test` evidence file for the exact source,
configuration, dependencies, analyzer version, revision and profile. Pass it to
the head snapshot with `--evidence`. Keep scenario IDs in policy explicit.

The release's F00-F05 harness executes locally authored fixtures only, with a
scripted model, no external network and independent sink reads. It is not a
general-purpose sandbox for untrusted PR code. Your application runtime tests
need their own appropriate execution boundary. The static snapshot stage does
not execute the application.

Inventory evidence can show that a named tool or host was loaded in a build.
It cannot prove its effective permissions or that a requested operation ran.
Treat evidence inputs as attestations from trusted producers, not authenticated
proof supplied by the JSON format itself.
