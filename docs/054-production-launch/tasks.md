# TASKS-054 — Production launch pattern

**In review** · 2026-12-20 · Owned by the project owner

[Specification](spec.md) · [Technical design](technical-design.md) · [Evidence and open trials](acceptance.md)

## Planning

- [x] **T01** Review the private runtime, quality gates, release contract,
  production backlog and latest initiative numbers. Draft the pattern and
  record both owner requirements. GitHub Actions initiates Terraform for
  every production asset. One AWS account supports multiple projects.
- [x] **T02** The project owner requested implementation of SPEC-054 on
  2026-12-20. No specific pilot, live infrastructure, external mail, exposure
  or deployment was selected or authorized.

## Build the shortest path to the first demonstration

After T02, work through T03–T08 in order. Prepare and test each component
offline before using it on an authorized isolated target. Keep unrelated
platform improvements out of this sequence.

- [x] **T03** Create the versioned launch plan, inventory, release record
  extensions and assessment runbook. Test a representative web/API project and a
  static-only fixture, including hidden mock dependencies, missing
  Terraform coverage, unsupported providers and conflicting registrations.
  **PL-AC01, PL-AC02, PL-AC09**
- [x] **T04** Implement the readiness skill and extend the release skill,
  contract and tests for a verified empty target. Add all six runbooks,
  project opt-in, complete resource packaging, hashes and adoption previews.
  Test preservation of local edits, blocked operations, resumption and
  missing prerequisites in independent offline scenarios. Fresh client
  discovery remains with T11. **PL-AC01, PL-AC07, PL-AC08**
- [ ] **T05** Supply reusable product Terraform roots and authorized GitHub
  Actions workflows. Cover the account registry, isolated project workspaces,
  delegated access, capacity allocations, HCP plan and apply roles,
  immutable builds and promotion, reviewed run identity, drift and inventory.
  Prove no asset bypasses Terraform, including third-party services, static
  content, migrations, rollout, withdrawal and recovery. Test denied access,
  stale plans, replacement and duplicate dispatch.
  **PL-AC02, PL-AC03, PL-AC07, PL-AC09**
- [ ] **T06** Adapt a synthetic pilot in its own reviewed repository. Replace
  demo routes, UI, data, dependencies, docs and tests outside its scope.
  Update registrations, OpenAPI and clients together. Keep health, security
  and standards. Implement public routing, identity, runtime secrets, limits
  and alerts. Prove both ingress choices in fixtures and no regression in the
  private path. Preserve published starters. **PL-AC03, PL-AC04, PL-AC08**
- [ ] **T07** Implement private RDS, initialization, migration and restore
  controls. Replace captured mail with a restricted real delivery path and
  test inbound and reply variants. Check empty and retained data, interrupted
  work, message deduplication and the sending stop switch. Map local and CI
  quality gates and review every adaptation. **PL-AC04, PL-AC05, PL-AC06**
- [ ] **T08 — First demonstration.** Confirm the authorized pilot, budget,
  domain, test inbox, synthetic data, time window, public test surface and
  recovery scope. Use the reviewed staging pipeline. Record the external
  browser submission, persisted result, delivered receipt, fresh authenticated
  reopen, second-user denial and private capture check. Fix observed blockers
  before expanding scope. Isolated tests cannot close this milestone.
  **PL-AC02, PL-AC04, PL-AC06, PL-AC07**

## Rehearse recovery and finish the pattern

- [ ] **T09** Rehearse withdrawal on first launch, a second release with
  retained data, failed health, compatible rollback and incompatible schema
  recovery. Prove restored reads and writes, time and data loss limits, mail
  suppression and alert delivery. Verify a lost receipt resumes exactly one
  run. Record [SPEC-009 AC-005](../009-release-promotion-skill/acceptance.md)
  separately only if its fresh-client conditions were met.
  **PL-AC05, PL-AC06, PL-AC07**
- [ ] **T10 — Second project in the same account.** With scoped authorization,
  onboard a second isolated staging project alongside the first. Test independent
  releases, failed candidate readiness and cross-project denials. Check
  conflicting names, DNS, CIDRs, state access and quota shortfall without
  exhausting real capacity. Upgrade, roll back and retire only the
  second project via Terraform from GitHub Actions. Compare the first
  project's digests, data markers, role access, cost tags and health before
  and after. Confirm a no-change plan. Verify shared resources remain owned. **PL-AC09**
- [ ] **T11** Have a fresh operator use the packaged guidance. Verify actual
  workflow and Terraform ownership against staging, including a repeat plan,
  credential isolation, rotation and private preview. Run relevant repository,
  package, product and Terraform checks in the [design](technical-design.md)
  locally and in CI. Demonstrate that missing consent, unsupported assets
  and failed health block launch. **PL-AC01–04, PL-AC07, PL-AC08**
- [ ] **T12** Record sanitized evidence per criterion, including scope,
  revision, CI, GitHub and HCP runs, live observations, limitations and owner
  disposition. Account for retained resources and costs. Retire only authorized
  rehearsal assets via the same pipeline. Record implementation review and
  merge, then update the catalogue against actual acceptance. **PL-AC01–09**

## Foundation follow-up · 21 December 2026

- [x] **T05a** Support APIs with their own account store using the
  [application database profile](../../templates/production/v1/foundation/README.md#bind-database-credentials-for-an-application).
  Verify a production-only API and a neighboring pilot with distinct
  credential shapes in [mock plans](acceptance.md#application-database-profile).
  Live enrollment and credential access tests remain open under T05.
  **PL-AC02, PL-AC03, PL-AC09**

- [x] **T05b** Supply the independent [management bootstrap](../../templates/production/v1/bootstrap/README.md)
  and exercise a temporary API rehearsal with a separate production
  allocation and a neighboring project. Check the protected phases,
  mandatory policy, missed initialization, immutable GitHub subjects,
  main protection and opt-in regional task definition visibility in
  [offline plans](acceptance.md#management-and-api-enrollment).
  Issuer authorization, effective IAM access, live isolation and
  enrollment remain open under T05. **PL-AC02, PL-AC03, PL-AC09**

- [ ] **T05c** Exercise [private sole-operator enrollment](../../templates/production/v1/sole-operator.md)
  separately for management and for a container project beside a reviewed
  neighbor. Verify the private repository, owner, current main, original
  build and exact HCP run. Reject mismatched identities, conflicting
  settings within an entry, stale runs and changed candidates. Confirm the
  owner can plan and apply without GitHub environment reviews, required
  checks or attestations.
  Verify that the credential issuer, mandatory policy, phase separation
  and independent workspace state still work on the authorized target.
  Record [offline and live evidence](acceptance.md#private-sole-operator-profile)
  separately. **PL-AC02, PL-AC03, PL-AC07, PL-AC09**

- [ ] **T05d** Verify [the public GptClaw foundation](../../templates/production/v1/sole-operator.md#manage-the-foundation-from-public-gptclaw)
  with the original repository and owner IDs and the fixed foundation
  target. Exercise mismatched or missing records, target changes and
  wrong visibility. Confirm the public request contains only an opaque ID
  and fingerprint. Verify absence of private inputs in logs, binding
  rotation after reconciliation, separate Dev identities and no product
  dispatch from public GptClaw. Record [live evidence](acceptance.md#public-gptclaw-foundation)
  only during authorized verification. **PL-AC02, PL-AC03, PL-AC09**

- [ ] **T05e** Establish the administrative path for the first account.
  Verify the operator, administrative workspace, credential issuer and
  approved AWS grants. Exercise [the bootstrap workflow](../../.github/workflows/foundation-bootstrap.yml)
  from GitHub Actions using the same Terraform configuration on plan and
  apply. Prove the AWS identity, HCP policy and sealed bindings. Reconcile
  live inventory and a repeat plan before enrollment. **PL-AC02, PL-AC03, PL-AC09**

- [ ] **T05f** Exercise the [Free initial setup](../../templates/production/v1/initial/README.md).
  Both account runs applied on 21 December and the project owner confirmed
  temporary access removal. See [live results and remaining verification](acceptance.md#initial-account-on-hcp-terraform-free).
  Confirm the temporary exception, main-only environment, owner access
  inventory, existing issuer and an empty administrative workspace.
  Prove exact trust and account runs, AWS role restrictions, separate
  state, budget delivery and credential removal. Carry the outstanding
  evidence into [SPEC-055](../055-project-enrolment/tasks.md) and keep this
  task open until verified. T05e remains the independent
  scoped-team path. **PL-AC02, PL-AC03, PL-AC09**

## Handover

The [v1 source](../../templates/production/v1/README.md) covers the offline
work for T05–T07, including a portable pilot, IAM declarations,
workflow templates, HCP policy and mock tests. Live permissions, pilot
repository adoption, controlled delivery and restore still need a selected
target. T08–T12 remain open. Defer additional
provider variants and multi-region designs until a selected product needs them.
Reassess priorities if successive changes do not advance the demonstration.
Never defer a required security, privacy, recovery or data-integrity check.

For each later product repeat the assessment, obtain its own reviewed
infrastructure and release scope, and use its production runbooks. Record
actual public behavior and acceptance there. This checklist grants no
standing permission to deploy.
