# TASKS-051: Template CI repair

[Spec](spec.md) · [Design](technical-design.md). Owner: project owner.

- [x] CI-T01: Inspect failed main jobs, policy and active release contracts.
- [x] CI-T02: Author patched immutable successors and validate frozen dependencies.
- [x] CI-T03: Add explicit retirement ledger, matrix validation and negative tests.
- [x] CI-T04: Update private integration coverage and bounded failure diagnostics.
- [ ] CI-T05: Run local/CI gates, record acceptance evidence and publish a PR.

## December follow-up on PR #135

- [x] Reproduce the active audit failures and refresh the frozen graphs in
  eleven 1.2.1 successors. Preserve old release bytes and exact selection.
- [x] Update the ledger, source default, private integrations and runbooks.
  Test the mobile patch restrictions, preview copies and native archives.
- [x] Confirm complete generation, matrix and private integrations on `4f8418e`.
  See [acceptance](acceptance.md) for the separate host profile repair.

## Parser repair on PR #143

- [x] Reproduce #139 and publish the static and four Expo successors in
  the review branch. Preserve all earlier release bytes.
- [x] Check both jsdom override selectors, exact patch validation, historical
  generation routing and the release catalogue against the merged baseline.
- [ ] Confirm the [quality matrix and private application checks](https://github.com/danielbardsley/gptclaw/pull/143/checks)
  before merge. Record the final runs on the PR.

## Expo audit repair on PR #144

- [x] Reproduce both vulnerable lock graphs and verify both patched graphs
  under the pinned Node and pnpm versions with no advisory exceptions.
- [x] Seal the four 1.2.3 successors, check the historical release bytes,
  update the mobile fixtures and verify exact override restrictions.
- [ ] Confirm all generated checks, private application checks and the
  complete repository suite on the final [PR revision](https://github.com/danielbardsley/gptclaw/pull/144/checks).
