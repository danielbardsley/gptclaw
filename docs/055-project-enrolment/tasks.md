# Tasks 055 · First production enrolment

**Implementation in review · Project owner** · [Specification](spec.md) · [Technical design](technical-design.md) · [Evidence](acceptance.md)

## Implementation and live proof

Follow the [project owner's decision of 21 December 2026 ET](spec.md#branch-decision).
Keep existing protections. No new ruleset, direct-push denial test, paid
plan or second reviewer is required. Live access and production changes
remain separate from code review.

- [x] **EN-T01 · Baseline**. Reconcile [the first two applies](../054-production-launch/acceptance.md#initial-account-on-hcp-terraform-free)
  and owner-confirmed removal of temporary credentials. Identify the gaps
  in ongoing access. **EN-01 → EN-AC01**
- [x] **EN-T02 · Feasibility**. Document [costs](costs.md), scoped App
  permissions and owner trust. Implement the inert integration trial and
  result checks before any product AWS write grant. **EN-02 → EN-AC02**
  - [ ] Verify actual HCP capacity, App consent, GitHub OIDC claims,
    AWS quotas, issuer ownership and administrative scope privately.
- [x] **EN-T03 · Continue existing state**. Package complete roots, check
  workspace and state identity, verify the exact plan, confirm by receipt
  and recover an uncertain response by observation. **EN-01, EN-05 → EN-AC01, EN-AC05**
  - [ ] Verify live baseline no-change plans, Dev marker, role identities
    and budget privately. Keep T05f pending until alert delivery is observed.
  - [x] Implement the optional `github-issuer` phase, scoped policy generator
    and offline issuer retention tests for EN-AC01 and EN-AC02.
  - [x] Replace multi-line setup pastes with a non-interactive
    [account file helper](../../templates/production/v1/prepare_account.py).
    Exercise the real preflight against synthetic inputs and verify
    private file permissions. **EN-01 → EN-AC01**
  - [x] Check both account states and input categories on the workstation
    before transferring the initial team token. Test an omitted snapshot
    flag, conflicting state versions, and misplaced credentials. **EN-01, EN-05 → EN-AC01, EN-AC05**
  - [ ] Where absent, independently review and create only the issuer.
    Verify its URL, sole STS audience, tags, 15-address no-change refresh,
    access closure and unchanged foundation before project registration.
- [x] **EN-T04 · Publication**. Add the pinned publisher, private push
  caller, App and workspace bindings, credential cleanup and check for
  an exact HCP result. Isolate the source under `enrolment/product/` and
  publish only `product/` on the generated branch. **EN-02 → EN-AC02**
  - [ ] Trace an owner push to `release/production` through Actions to
    the generated `terraform/production` commit. Match its SHA to exactly
    one automatic HCP marker update, workspace, run ID and trusted terminal
    result. Verify failure and recovery before enabling AWS writes.
- [x] **EN-T05 · Enrolment**. Validate the private inventory and a second
  synthetic project. Stage separate build, deployment and readback roles,
  immutable registry, reservations and private bindings. **EN-03 → EN-AC03**
  - [x] Allow deferred DNS in the private inventory. Test both zone
    fields, unique labels and inventory fingerprints. Verify that private
    network and capacity reservations never select application resources
    or change Terraform packages or product exports. **EN-03 → EN-AC03**
  - [ ] Enrol the selected private project, verify real isolation,
    reconcile AWS and HCP inventory and revoke temporary access.
- [x] **EN-T06 · Demonstration path**. Implement initial log group,
  tag update, readback, refresh and forward recovery. **EN-04, EN-05 → EN-AC04, EN-AC05**
  - [ ] With setup credentials gone, exercise both deployments, dropped
    receipts, non-sensitive denied reads, recovery and clean refreshes.
    Confirm unchanged Dev and independently recheck the two account roots.
- [x] **EN-T07 · Handover**. Provide the [registration](../../runbooks/register-production-project.md)
  and [deployment](../../runbooks/deploy-enrolled-project.md) procedures,
  rotation constraints and verification record. **EN-01–05 → EN-AC01–05**
  - [ ] Record private evidence, CI, final costs and owner acceptance
    before marking the feature delivered.

## Verification for implementation

Use the [existing production CI](../../.github/workflows/production-templates.yml)
and add every new Terraform root, workflow path and adapter suite to it.
Use the repository's prepared Python 3.12 environment. Keep new acceptance
records free of credentials, Terraform state, plan bodies and private names.

| Layer | Required checks |
|---|---|
| Local and CI | In each affected root under Terraform 1.16.5 run `terraform fmt -check -recursive`, `terraform init -backend=false -input=false -lockfile=readonly`, `terraform validate` and `terraform test` with reviewed mock fixtures. From the repository root run `./scripts/check-repository.sh` and `git diff --check`. Keep existing policy and pilot jobs. |
| Contracts | Run `python3 -B -m unittest discover -s scripts/tests -p 'test_production_*.py'` and `python3 -B -m unittest discover -s templates/production/v1/bootstrap/tests`. Cover stale/duplicate requests, blank IDs, expired access, lock ownership, state sharing, changed inputs, no-op status, collisions, redaction, replacement and loss of response. Test the selected product's own adapter and CI separately. |
| Live proof | Verify App identity and both branch tips before activation. Test wrong workflow, wrong repo/ref and stale release rejection by the publisher. Check real denied reads on authorised non-sensitive targets. Use policy simulation and fixtures for prohibited writes. Record AWS and HCP evidence separately. Neither mocks nor a speculative plan prove an apply. |
