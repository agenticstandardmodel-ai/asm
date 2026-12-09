# Documentation and PyPI release maintenance

## Current publication status

Verified on **December 9, 2026**: [agentic-structural-model 0.1.0](https://pypi.org/project/agentic-structural-model/0.1.0/) is available on production PyPI. The [publication run](https://github.com/agenticstandardmodel-ai/asm/actions/runs/48296226922) succeeded. Both uploaded distributions are not yanked and match the SHA-256 values pinned in `.github/workflows/pypi.yml`:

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

## Existing CI and publishing behavior

`.github/workflows/ci.yml` runs on pull requests and pushes to `master`. It tests Python 3.10–3.13; on 3.13 it builds distributions, runs `twine check --strict`, installs the wheel in a separate environment, and tests it using source-archive fixtures. It has no PyPI upload step. Local or CI validation builds are not release uploads.

`.github/workflows/pypi.yml` is a **one-time initial 0.1.0 publication workflow**, not a general next-release pipeline. It runs only by manual dispatch on `master`, defaults `publish` to false, downloads the existing release artifacts, verifies fixed digests and the fixed tag commit, and publishes through the `pypi` environment using Trusted Publishing when explicitly enabled.

Its first registry check deliberately stops if the project already exists. Now that publication succeeded, **rerunning even its validation-only mode stops at that check**. It will not refresh the PyPI description or release a later version. Do not remove that guard just to repeat the old upload.

For a future authorized release, maintainers must review a distinct version/tag/artifact plan and update the workflow for the existing project's ownership and release validation. Build from the reviewed commit, validate metadata and clean wheel/source installs, approve publication, then verify production PyPI. This documentation update leaves the package version, tags, publishing workflow, and external settings unchanged.
