# UniqueOSS ING Manifest Check

A candidate GitHub composite action for ING 0.1.2. It validates one explicitly selected local `.ing` manifest and, optionally, verifies the structure and checksum of one existing local JSON snapshot. It does not capture snapshots, execute tasks, plan changes, scan a repository, read the artifacts named in a manifest, regenerate files, post comments, or change repository state.

## Example

This is a **local candidate**, not a currently published Marketplace listing. Once this action has passed the hosted qualification matrix and been released in an official action repository, use its exact reviewed commit SHA. Example syntax (the placeholder must be replaced by an actual SHA):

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
      - uses: uniqueopensource/ing-action@REVIEWED_COMMIT_SHA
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

Local tests use synthetic documents and the actual published wheel. Hosted testing of the composite metadata and execution on Ubuntu, Windows and macOS remains pending.

- Official ING release: https://github.com/uniqueopensource/ING/releases/tag/v0.1.2
- Official package: https://pypi.org/project/uniqueoss-ing/0.1.2/
- SHA-256 of public wheel: `f48163307302a6386db11196866b06b0d1dabfc4457db69924554188f0e2c9c0`

Marketplace publication requires a public action repository with one root metadata file, a unique Marketplace-compatible action name, acceptance of the Marketplace Developer Agreement by an authorized owner, a tagged release and 2FA. Check the current official instructions: https://docs.github.com/en/actions/how-tos/create-and-publish-actions/publish-in-github-marketplace. A dedicated action-only repository (proposed: `uniqueopensource/ing-action`) avoids mixing the main application's release lifecycle with the action's packaging. No permissions, agreements, tags, release assets or Marketplace listing have been created for this candidate.

Apache-2.0; see LICENSE.
