# Acceptance 056 · Shared production

**Draft · 1 January 2027 · Project owner · No live acceptance**

[Specification and criteria](spec.md#acceptance-criteria) ·
[Design and pricing](technical-design.md) · [Tasks](tasks.md)

## Planning evidence

- Reviewed GptClaw `fa04fed` on `main`, including the
  [054 account evidence](../054-production-launch/acceptance.md#initial-account-on-hcp-terraform-free),
  [055 verification](../055-project-enrolment/acceptance.md), launch and
  enrolment roots, policy, release adapters and workflow paths. The existing
  account evidence belongs to those initiatives. It establishes no 056 trial.
- Reviewed private DogStats `docs/018-aws-api-foundation/`, including its
  acceptance and task records, API release and database paths, build,
  Terraform defaults and test fixture. The product has separate offline
  evidence. Preserve registration details, private run references and live
  inventory in that repository.
- Checked public regional AWS offers and service documentation. The
  [calculation](technical-design.md#monthly-aws-costs) uses specified example
  volumes and a fixture database size for comparison. Project fit, actual
  region, HCP capabilities, any subscription quote and budget approval
  remain unverified. No cost here is observed production expenditure.

## Criterion status

The project owner owns all remaining decisions. Record the actual revision,
date, environment, authorised scope, redacted observations, pass or failure,
remediation and reviewer for each criterion. Keep account identifiers,
plans, state, credentials, payloads and raw logs out of public evidence.

| Criterion | State | Evidence available and remaining action |
|---|---|---|
| SP-AC01 | Pending | Five estimates and sensitivities are documented. Confirm pricing region, quotas, measured fit, HCP controls and accepted budget. |
| SP-AC02 | Pending | Existing account and offline enrolment evidence only. Prove retained identities, terminal feedback, restricted grants, approval and interruption controls. |
| SP-AC03 | Pending | Topology and negative cases specified. Observe two projects, TLS, renewal, blocked direct traffic, allowed egress, throttling and cold starts. |
| SP-AC04 | Pending | Role and migration design only. Prove two-database grants, rotation, overload, denial and interrupted upgrade with retained rows. |
| SP-AC05 | Pending | Complete the external persistence test on the rehearsed digest and separately on approved production. Recheck private Dev and capture. |
| SP-AC06 | Pending | Observe failed and successful releases, rollback, incompatible recovery, bounded scaling and removal of temporary capacity. |
| SP-AC07 | Pending | Measure a single-project PITR recovery with the neighbour writing. Record full-outage exercise, loss decision, clone protection and expiry. |
| SP-AC08 | Pending | Prove onboarding, alert receipt, containment, retirement, unaffected neighbour, residual costs and dedicated exit review. |

## Verification and handover

Local checks against `fa04fed` on 1 January 2027 passed.

- `git diff --check` and `git diff --cached --check` checked whitespace.
- An inline `python3` check with Markdown parsing verified 61 relative links
  and anchors, consistent table widths, two Mermaid blocks, unique numbering
  and coverage of 10 requirements, 12 tasks and eight pending criteria.
  Diagram rendering was not tested.
- A decimal recalculation checked the monthly table and 16 outbound cases.
  The first local calculation helpers mishandled integer zero and the formula
  column. Corrected reruns passed without any change to the estimates.
- Public HTTP HEAD checks returned 200 for all 46 external source URLs.
  The rate review used the linked pricing pages and public offers.

The documentation
PR carries its reviewed revision and any hosted checks. Implementation,
its CI, staging, production, recovery and owner acceptance remain pending.
No Terraform, application or repository behaviour changes are proposed in
the diff. Terraform tests, builds, repository script suites and live
operations are outside this documentation check.

The next decision is [SP-T02](tasks.md#phase-0--review-the-design). Keep
the catalogue at Draft. A targeted documentation revert can withdraw the
proposal without altering deployed resources or previously recorded approvals.
