# Documentation and PyPI release maintenance

The 0.3 candidate adds application snapshot/compare validation. Release tags may
use a final version (`v0.3.0`) or an explicit release candidate (`v0.3.0rc1`). The
manual workflow still defaults to validation without publishing. Its gates now
include JSON contract tests, the installed-wheel snapshot demo and F00-F05
controls, plus pinned local framework protocols. Framework packages are installed
only in the isolated validation environment, not as ASM runtime dependencies.

## Initial publication record

Verified on **December 9, 2026**: [agentic-structural-model 0.1.0](https://pypi.org/project/agentic-structural-model/0.1.0/) is available on production PyPI. The [publication run](https://github.com/agenticstandardmodel-ai/asm/actions/runs/48296226922) succeeded. Both uploaded distributions are not yanked and match the SHA-256 values pinned in the initial 0.1.0 publishing workflow:

| Artifact | SHA-256 |
| --- | --- |
| `agentic_structural_model-0.1.0-py3-none-any.whl` | `1f3a3ce4d95d131e96e7d4867b5354bebe2614f49c471d388444814cef241e80` |
| `agentic_structural_model-0.1.0.tar.gz` | `f55e5efcff44f9beecc18511479afd4413cb264b128e5494a994bb63eb958f98` |

Installation from PyPI was verified in an isolated Python 3.13 environment, including version/import checks, `asm --help`, and all 90 repository tests against the installed package. This is a dated observation, not a promise about future availability.

## Step 5: update the public documentation

After publication is verified:

1. Prepare and review a documentation PR against `master`. Show the normal pip command, a complete minimal analysis, expected output, CLI/API guidance, and known limitations. Validate examples against the **published wheel**, not just an editable checkout.
2. Merge the approved library PR to update GitHub's README and linked guides. This does not upload a package.
3. Prepare the matching installation and developer-guide edits in the website's own repository. Review and deploy those through the website's existing process. Website deployment and repository visibility are separate decisions; a public site does not require making its source repository public.
4. Verify the deployed links and installation command. Keep reproducibility pins in recorded experiments separate from the general installation instructions.
5. If the PyPI project description itself should change, plan a **separately authorized new package version**. GitHub and site edits can ship without that release.

A documentation PR is not authorization to publish. Do not dispatch a publishing workflow, move a released tag, delete/re-upload release files, or bump a version merely to complete Step 5.

## Where the PyPI description comes from

`pyproject.toml` declares `readme = "README.md"`. The build embeds that README in distribution metadata; PyPI displays the uploaded long description. The short description, supported Python versions, dependencies, license, and project links also come from package metadata. See PyPI's [project description documentation](https://docs.pypi.org/project-management/project-descriptions/) and [metadata guide](https://docs.pypi.org/project_metadata/).

| Change | When readers see it |
| --- | --- |
| GitHub README or `docs/` edit | When merged to the branch readers view |
| Website content | When its reviewed change is deployed |
| PyPI embedded README or package metadata | When newly built artifacts for an authorized new version are uploaded |

The existing 0.1.0 artifacts contain their original README. Editing GitHub cannot rewrite that embedded content. Do not rebuild and try to replace the published 0.1.0 files. Keep README links absolute so a future uploaded description can link to GitHub documentation from PyPI.

## Current CI and publishing behavior

`.github/workflows/ci.yml` runs on pull requests and pushes to `master`. It tests
Python 3.10–3.13, builds distributions, checks metadata, and tests an installed
wheel. Ordinary pushes and PRs do not upload to PyPI.

`.github/workflows/pypi.yml` now supports subsequent, explicitly authorized
releases to the existing ASM project. It retains the registered workflow name,
`pypi` environment, and Trusted Publishing identity. No permanent token is needed.
It runs only by manual dispatch from `master` and defaults publication to false.

For an authorized release:

1. Update `pyproject.toml`, `asm.__version__`, `CHANGELOG.md`, and developer docs
   in a reviewed PR. Keep the installation guidance and examples valid for the
   release. Verify metadata and the embedded README with a local build.
2. Merge after CI passes, then create a new immutable `vX.Y.Z` tag at the reviewed
   commit on `master`. Never move a released tag or overwrite existing artifacts.
3. Run the PyPI workflow from `master` with `release_tag`, the full `expected_sha`,
   and `publish=false` for validation. It verifies tag/commit/ancestry, matching
   package and import versions, the existing project's repository link, and that
   the version does not already exist. It builds and checks distributions, clean
   wheel/source installations, the regression suite, and documented walkthroughs.
4. With explicit release authorization, run with `publish=true`. The same checks
   run before the separate publishing job verifies artifact checksums and uploads
   through the existing `pypi` environment. Any configured environment approval
   still applies. Do not bypass it or substitute an unreviewed artifact.
5. Verify the new version, files, description, and clean installation on production
   PyPI. Download the run's `asm-release-distributions` artifact and attach those
   exact files and `SHA256SUMS` to the corresponding GitHub release.
6. Keep the website's general install command unpinned and its latest-release
   display sourced from PyPI. Link detailed guidance to the maintained library
   docs, and review release-specific examples/coverage with each release. Recorded
   experiments can retain their original pins. Deploy reviewed site content through
   its existing private-repository process.

The corrected README becomes visible on the main PyPI project page and the newly
published version's page. The explicit `/0.1.0/` page retains its historical
README. Use the unversioned project URL when linking to current installation docs.

The original workflow was only for first publication: it required an unregistered
project and reused fixed 0.1.0 artifacts. That workflow remains in Git history;
the current workflow does not attempt to republish those files.
