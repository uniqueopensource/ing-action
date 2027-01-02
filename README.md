<div align="center">

<h1>ING Manifest Check</h1>

**Validate ING manifests and saved evidence in GitHub Actions.**

[Website](https://uniqueoss.com) · [Releases](https://github.com/uniqueopensource/ing-action/releases) · [Issues](https://github.com/uniqueopensource/ing-action/issues)

[![GitHub stars](https://img.shields.io/github/stars/uniqueopensource/ing-action?logo=github&label=stars&color=F5B301)](https://github.com/uniqueopensource/ing-action/stargazers)
[![License](https://img.shields.io/badge/license-Apache%202.0-2EA44F)](LICENSE)

</div>

Run one of these in your repository. It saves the workflow, ready for you to edit.

**Windows (PowerShell)**

```powershell
New-Item -ItemType Directory -Force .github/workflows | Out-Null; irm https://raw.githubusercontent.com/uniqueopensource/ing-action/main/docs/workflow.yml -OutFile .github/workflows/ing.yml
```

**macOS and Linux (Terminal)**

```sh
curl -fsSL --create-dirs -o .github/workflows/ing.yml https://raw.githubusercontent.com/uniqueopensource/ing-action/main/docs/workflow.yml
```

A GitHub composite action for ING 0.1.2, available on GitHub Marketplace as a pre-release. It validates one explicitly selected local `.ing` manifest and, optionally, verifies the structure and checksum of one existing local JSON snapshot. It does not capture snapshots, execute tasks, plan changes, scan a repository, read the artifacts named in a manifest, regenerate files, post comments, or change repository state.

## Example

Use the exact tested commit SHA in your workflow. The same commit is tagged `v0.1.2`.

```yaml
permissions:
  contents: read
jobs:
  validate:
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
        with:
          persist-credentials: false
      - uses: actions/setup-python@a26af69be951a213d495a4c3e4e4022e16d87065b
        with:
          python-version: '3.12'
      - uses: uniqueopensource/ing-action@1ccf114e36b4d317d751667b920a3d5c59d18996
        with:
          manifest: examples/report/work.ing
          snapshot: evidence/baseline.json # optional
```

## Inputs and outputs

- `manifest` (required): workspace-relative, POSIX-style path ending in `.ing`, max 4 MiB.
- `snapshot` (optional): workspace-relative path ending in `.json`, max 64 MiB. The snapshot can be independently verified; no relationship to the selected manifest is asserted.
- `manifest-status`: fixed value `valid` on success.
- `snapshot-status`: fixed value `checksum-and-structure-valid` or `not-checked`.

Bad inputs or invalid documents fail the step rather than silently succeeding. A valid manifest is not an assertion that local artefacts exist or requirements have been fulfilled. A checksum-valid snapshot is not proof of authenticity.

## Trust boundaries

Inputs are passed as environment variables, not interpolated into executable shell code. The action only reads the specified local regular files, rejecting absolute paths, traversal, symlink/reparse components, Windows device names and oversize inputs. It copies them into a private runner temporary directory and performs read-only ING checks there. Use a trusted, isolated runner and workspace with no concurrent adversarial modifications; this is not a sandbox for arbitrary untrusted local processes or mounted filesystems.

The only planned network retrieval is the fixed official ING 0.1.2 wheel from PyPI's file CDN. It has a pinned SHA-256 in `requirements.txt`, redirects are rejected, normal TLS verification is used, and the bytes are verified before offline installation. No source builds, transitive dependencies, arbitrary package indexes or remote URLs are accepted. Validation subprocesses receive a reduced environment without repository tokens, user manifest input or custom Python import paths, and document content/error details are not posted or printed. The action itself needs no GitHub permissions; an example checkout requires `contents: read` with persistent checkout credentials disabled.

## Qualification and distribution

The [hosted qualification run](https://github.com/uniqueopensource/ing-action/actions/runs/51346222673) passed all three jobs at the exact released commit `1ccf114e36b4d317d751667b920a3d5c59d18996`. Tests use synthetic documents and the actual published wheel. Ubuntu and macOS passed all five unit tests; Windows passed four tests with one symlink test skipped because the runner lacked symlink creation privileges. The composite action's positive validation and expected rejection of malformed input passed on each platform. These checks do not constitute independent security certification.

- Official ING release: https://github.com/uniqueopensource/ING/releases/tag/v0.1.2
- Official package: https://pypi.org/project/uniqueoss-ing/0.1.2/
- SHA-256 of public wheel: `f48163307302a6386db11196866b06b0d1dabfc4457db69924554188f0e2c9c0`

- GitHub Marketplace (pre-release): https://github.com/marketplace/actions/uniqueoss-ing-manifest-check
- Action release: https://github.com/uniqueopensource/ing-action/releases/tag/v0.1.2

This repository contains the dedicated action only. Its published tag identifies the tested source.

Apache-2.0; see LICENSE.

<!-- CONTRIBUTORS:START -->
<h2>Contributors <a href="https://github.com/uniqueopensource/ing-action/graphs/contributors"><img src="https://raw.githubusercontent.com/uniqueopensource/ing-action/main/.github/contributors/count.svg" alt="2" height="20" align="top"/></a></h2>
<p>
  <a href="https://github.com/KPhanindraReddy" title="KPhanindraReddy"><img src="https://raw.githubusercontent.com/uniqueopensource/ing-action/main/.github/contributors/kphanindrareddy.svg" width="40" height="40" alt="KPhanindraReddy"/></a>
  <a href="https://github.com/claude" title="claude"><img src="https://raw.githubusercontent.com/uniqueopensource/ing-action/main/.github/contributors/claude.svg" width="40" height="40" alt="claude"/></a>
</p>
<!-- CONTRIBUTORS:END -->
