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
- [ ] Confirm complete generation, matrix and private integration results on the
  PR head. Track the separate host profile blocker in [acceptance](acceptance.md).
