# Tasks 055 · First production enrolment

**Draft · 21 December 2026 · Project owner** · [Specification](spec.md) · [Technical design](technical-design.md)

## Prepare and prove the path

- [x] **EN-T01 · Baseline**. Reconcile [the first two applies](../054-production-launch/acceptance.md#initial-account-on-hcp-terraform-free)
  and operator-confirmed credential removal. Identify the Free plan and
  release workflow gaps. Scope the private project under its existing
  plan. Draft only. No implementation, spend or live access authorised.
- [ ] **EN-T02 · Feasibility first**. Review the proposal, writer trust,
  costs and named access with the project owner. Verify private GitHub
  branch rules and App eligibility, provider support, HCP Free headroom,
  identity claims, service ownership and administrative credential scope.
  Estimate registration and recurring cost, including Secrets Manager,
  ECR scanning and any GitHub subscription. If enforcement is unavailable,
  report the precise prerequisite before building the rest. **EN-02 → EN-AC02**
- [ ] **EN-T03 · Continue existing state**. After implementation approval,
  build the account configuration packager, guided preflight and serialised
  plan, exact confirmation and observation path. Exercise it first on
  synthetic existing state. With scoped live authority, verify the two
  baseline plans, budget and prior apply identities. Check effective grants
  and denials, preserve private evidence and read the Dev marker. Keep
  budget email receipt pending until observed. Do not manufacture spend.
  **EN-01, EN-05 → EN-AC01, EN-AC05**
- [ ] **EN-T04 · Prove restricted publication**. Implement the pinned
  publisher, private workflow and Terraform-managed repository and workspace
  bindings. Provide one setup guide that handles consent, checks each saved
  setting, tracks progress and removes temporary access on interruption.
  In the authorised private repository demonstrate direct push rejection,
  verified publication and automatic HCP processing of an inert change.
  Verify terminal apply correlation and fail closed on missing or stale
  results. Require this proof before product mutation rights. **EN-02 → EN-AC02**
- [ ] **EN-T05 · Enrol**. Validate the full registry and an additional
  synthetic neighbour. Review exact permission and state diffs. Provision
  only the selected project's access, reservations, registry and bindings.
  Confirm identity, project isolation and inventory. Revoke temporary
  access and test loss of access.
  **EN-01, EN-02, EN-03 → EN-AC01, EN-AC02, EN-AC03**
- [ ] **EN-T06 · Demonstrate twice**. From private main, create the future
  log group, then change only its revision tag in a fresh run. Record the
  action count, roles, source, branch head, HCP events, live readback and
  unchanged Dev. Require zero operator credential steps. Exercise dropped
  receipts, read-only denials, a forward recovery and refresh with no
  change. Recheck the account roots during authorised verification, never
  as part of everyday deployments. **EN-04, EN-05 → EN-AC04, EN-AC05**
- [ ] **EN-T07 · Handover**. Deliver the registration and deployment
  runbooks, access rotation, stop and recovery instructions. Record private
  evidence and costs per criterion, public sanitised status, PRs, CI,
  remaining limits and project owner acceptance. Reconcile T05f separately.
  Update the catalogue only to the state demonstrated. **EN-01–05 → EN-AC01–05**

## Verification for implementation

Use the [existing production CI](../../.github/workflows/production-templates.yml)
and add every new Terraform root, workflow path and adapter suite to it.
Use the repository's prepared Python 3.12 environment. Keep new acceptance
records free of credentials, Terraform state, plan bodies and private names.

| Layer | Required checks |
|---|---|
| Local and CI | In each affected root under Terraform 1.16.5 run `terraform fmt -check -recursive`, `terraform init -backend=false -input=false -lockfile=readonly`, `terraform validate` and `terraform test` with reviewed mock fixtures. From the repository root run `./scripts/check-repository.sh` and `git diff --check`. Keep existing policy and pilot jobs. |
| Contracts | Run `python3 -B -m unittest discover -s scripts/tests -p 'test_production_*.py'` and `python3 -B -m unittest discover -s templates/production/v1/bootstrap/tests`. Cover stale/duplicate requests, blank IDs, expired access, lock ownership, state sharing, changed inputs, no-op status, collisions, redaction, replacement and loss of response. Test the selected product's own adapter and CI separately. |
| Live proof | Verify the app identity and rules before activation. Test non-publisher, wrong repo/ref and stale release rejection. Check real denied reads on authorised non-sensitive targets. Use policy simulation and fixtures for prohibited writes. Record AWS and HCP evidence separately. Neither mocks nor a speculative plan prove an apply. |

The initial baseline and the draft are the only completed items.
Do not wait for unrelated starter fixes to write the spec. Preserve existing
security checks on any build that uses those dependencies.
