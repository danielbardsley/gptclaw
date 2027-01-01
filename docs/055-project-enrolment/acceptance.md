# SPEC-055 verification record

**Implementation in review. Live enrolment and owner acceptance are pending.**

The [initial account evidence](../054-production-launch/acceptance.md#initial-account-on-hcp-terraform-free)
covers the existing trust and budget. No new production credentials,
account changes, private repository configuration, product workspace or
deployment were used for this implementation.

## Local evidence

The implementation uses synthetic records and Terraform 1.16.5 provider
mocks. No local Terraform apply is part of verification.

| Check | Result |
|---|---|
| Backend-disabled init with read-only lockfiles, recursive format check, validation and Terraform tests | 23 bootstrap, 8 foundation, 3 inert and 5 product tests passed. |
| Production Python contracts | 83 passed. Includes the guided registration sequence, both branch tips, an existing service root, stale source and generated commits, conflicting HCP results, interrupted approval, observation without repeat confirmation, stale inventory, role checks and deployment by push. |
| Existing bootstrap and mail suites | 10 bootstrap and 4 mail tests passed. |
| [Rendered configurations](../../scripts/test-enrolment-aliases.py) | 17 rendered mock plans passed the controller's plan checks across both retained states and two synthetic repositories. HCP response metadata was simulated. |

Use the [verification commands](tasks.md#verification-for-implementation)
and [production template workflow](../../.github/workflows/production-templates.yml)
for repeat checks. Record the PR and CI run in the review. These results
cannot demonstrate live HCP or AWS behaviour.

The [21 December 2026 ET decision](spec.md#branch-decision)
trusts the project owner on both branches. Acceptance requires no proof
of direct-push denial. Revisit this decision before adding writers or
integrations.

## Optional account issuer verification

Local, synthetic checks for the issuer addition passed with the backend
disabled. Terraform 1.16.5 passed recursive formatting, read-only lockfile
initialisation, validation and 24 bootstrap tests. The rendered sequence
checked 19 plans, including the original two baselines, one issuer addition,
a 15-address refresh and two project registrations. The production Python
suite passed 89 tests, including the CLI flow, wrong issuer and audience,
a second creation attempt, unrelated changes and the scoped policy writer.
These checks used Linux and synthetic PowerShell-style input. Windows
execution, live provider ownership, AWS permissions, the HCP run and
access removal still need private evidence under EN-AC01 and EN-AC02.

## Enrolment before domain selection

Local checks passed with synthetic inputs. The production suite passed
92 tests, with 10 bootstrap and four mail tests also passing. The account
helper accepted two explicit JSON nulls through the simulated issuer
registration. Both DNS choices produced identical Terraform files, expected
actions and product registrations through activation. Tests rejected
partial records, duplicate labels and a changed inventory fingerprint.
The private product's nine offline checks passed with both the pinned
publisher and the updated helper. Their connected exports matched byte
for byte. Changing the reserved CIDR, label and peak allocation changed
the private fingerprint while leaving the management configuration,
expected actions and deployment files identical.

An additional offline rehearsal used the downstream repository identity,
reviewed publisher pin, generated exports and synthetic GitHub, HCP and
AWS responses. The publisher entry point passed provisional publication,
the connected marker, log creation, revision update and refresh. The
reader observed one simulated identity and creation time throughout.
Application files were excluded. No zone ownership, live deployment or
DNS change was tested.

## Workstation preparation

The new [account helper](../../templates/production/v1/prepare_account.py)
and the real `enrol.py preflight` ran with synthetic AWS CLI responses in a
temporary local directory. The production suite passed 96 tests, with 10
bootstrap and four mail tests passing separately. Tests covered private
files, conflicting inventory, wrong accounts, an untagged Dev VPC, missing
budget data, capacity, redacted errors and existing paths. The Windows CI
job exercises the same scenarios and checks the inherited file permissions.
Record its outcome in the PR. Live account review and enrolment remain open.

## First baseline interruption

The first issuer attempt stopped in the initial bootstrap check. The
registration step ended before its paced HCP reads could reach configuration
submission. There was no apply dispatch. The generic error did not identify
the failing response. Neither baseline nor the issuer has been accepted.

With synthetic metadata, omitting the snapshot flag reproduced an unhandled
lookup error in the earlier registration entry point. A Terraform variable
in place of a sensitive environment variable produced a different,
explicit rejection. The revised entry point accepted the no-change fixture
with and without the flag and refused a mismatched current state, malformed
resource metadata and a misplaced variable before submission. Tests also
checked that the initial workstation check stops before transferring the
team token on a bad input or divergent state. Live verification and closure
of temporary access require independent evidence.

## Private evidence still needed

| Criterion | Required live observations |
|---|---|
| EN-AC01 | Verify prior access closure and original role sessions, no-change plans for both existing states, retained budget and recipient, unchanged Dev health. Keep actual notification receipt under SPEC-054 T05f. |
| EN-AC02 | Verify the dedicated App installation and that only the minimal root from `enrolment/product/` and generated inputs and metadata reach HCP's `product/` directory. Trace the owner's `release/production` push through Actions and VCS ingress to one automatic marker apply. Match the trusted HCP sender, generated `terraform/production` SHA, workspace, run ID and terminal result. Check failure reporting, credential removal and closure after interruption. |
| EN-AC03 | Reconcile project reservation, account grants, exact repository, ECR, role policies, private state and bindings. Verify the unique label, zone ownership or explicit deferral, capacity, [costs](costs.md) and harmless identity checks. Leave application launch disabled. |
| EN-AC04 | After removing all setup access, use two owner pushes. Observe one retained log group and the later in-place tag update. Compare creation time, AWS principals and run outcomes. Record actual no-change plans for all three workspaces. |
| EN-AC05 | Verify read-only denials on approved targets, recovery from a lost receipt, forward repair, residual costs and unchanged Dev. Simulate prohibited writes only. |

First use the [registration procedure](../../runbooks/register-production-project.md).
The [deployment procedure](../../runbooks/deploy-enrolled-project.md)
explains the direct-write risk on the generated branch. An ordinary plan
check cannot substitute for terminal HCP feedback. If that evidence is
unavailable, stop before granting product AWS writes. Keep identifiers,
receipts and observations private. Exclude plans, state and credentials.
