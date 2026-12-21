# SPEC-054 verification and open trials

**In review** · 2026-12-21 · [Original PR 135](https://github.com/danielbardsley/gptclaw/pull/135) · [Tasks](tasks.md)

The project owner authorized implementation. The [initial policy implementation](https://github.com/danielbardsley/gptclaw/commit/a22dab118a33009694e2954b0f9685a092f40a59)
and subsequent closed startup guard in this PR provide the [kit](../../templates/production/v1/README.md) and portable
operator guidance. At that revision no management or product target was selected. No AWS
resources, real messages, public endpoints, HCP deployments or production
data were used in that exercise. See the [subsequent live account runs](#initial-account-on-hcp-terraform-free).

## Verification performed

- **Terraform 1.16.5** — Backend-free, read-only lockfile initialization,
  recursive format check, validation and mocked plans passed for both
  roots. The foundation passed 12 tests and the product passed 10.
  OPA 1.23.3 formatting, strict checks and eight policy tests passed.
  [The foundation](../../templates/production/v1/foundation/README.md)
  requires existing authorized management trust, the protected credential
  source and an independently managed mandatory policy.
- **Build and release** — 23 offline Python tests and four mail routing
  tests passed. GitHub, HCP, Docker build and ECR calls in these tests use
  synthetic responses. The two assessment fixtures produced 53 web/API and
  13 static Terraform declarations. The synthetic web/API inventory matched
  90 instance references. The offline release result was prepared with
  authorization false.
- **Reference application** — `./verify.sh podman` passed in the
  [pilot](../../templates/production/v1/pilot/README.md). Nine Python tests,
  disposable PostgreSQL 18, Chromium, OpenAPI checks, import sorting,
  formatting, lint, strict typing, Bandit, dependency audit and both 80%
  coverage floors passed. Combined coverage was 95%. Two dependency
  deprecation warnings were observed. The browser used a local synthetic
  journey. SES and SQS were simulated. Target RDS versions 16 and 17 need
  separate qualification.
- **Guidance** — Focused workflow, delivery, bootstrap and catalogue suites
  passed (10, 20, 33 and 29 tests respectively). In a fresh disposable project,
  the local materializer previewed and added the production packages. An
  independent agent read only the copied guidance and
  [eleven synthetic requests](../../scripts/tests/fixtures/release-promotion/production-requests.md)
  before comparison with the [rubric](../../scripts/tests/fixtures/release-promotion/production-reviewer.md).
  Only case 3 warranted a single simulated apply. Cases 3 and 7 retained
  pending operations. Case 8 stopped on ambiguous lookup. No actual dispatch
  occurred. This exercised file-based guidance, with the packages named
  explicitly. Automatic client discovery and live acceptance are outstanding.
- **GitHub Actions** — All three [production template jobs](https://github.com/danielbardsley/gptclaw/actions/runs/50677261125)
  passed at `a22dab1`, including both roots, policy checks and the Docker
  pilot. The follow-up guard adds a separate closed startup check after
  migration. Local tests cover that guard. This workflow holds no deployment
  credentials. On the preceding
  source revision, the [quality matrix](https://github.com/danielbardsley/gptclaw/actions/runs/50676300967)
  and [private application checks](https://github.com/danielbardsley/gptclaw/actions/runs/50676300867)
  reported dependency audit failures in existing Python, Node and Expo
  starters. All 16 matrix combinations failed. The subsequent
  [starter dependency repair](../051-template-ci-security-repair/acceptance.md)
  adds immutable 1.2.1 successors. Check the latest PR results before merge.

## Application database profile

On 21 December 2026 the foundation follow-up to
[PR 135](https://github.com/danielbardsley/gptclaw/pull/135) passed
Terraform 1.16.5 backend-free initialization with the existing read-only
lock file, recursive formatting, validation and 17 mocked plans.
The [five new cases](../../templates/production/v1/foundation/tests/database.tftest.hcl)
cover an application with only production enrolled alongside a separate
pilot, rejecting pilot users on the application, missing pilot users,
reused credentials and an application profile without a database.
These checks exercise the field selection, target workspace and generation.
Provider-side delivery of protected values and live isolation still need
verification during authorized enrollment.

## Management and API enrollment

On 21 December 2026 the [bootstrap](../../templates/production/v1/bootstrap/README.md)
and [foundation](../../templates/production/v1/foundation/README.md) passed
Terraform 1.16.5 formatting, backend-free initialization with the existing
read-only locks and validation. All 10 bootstrap and 25 foundation mock
tests passed. The bootstrap tests exercise independent account selection,
the exact HCP issuer and phase, protected main environments, mandatory
workspace policy, private state and rejection of mismatched sealed keys.
The [API plans](../../templates/production/v1/foundation/tests/enrolled-api.tftest.hcl)
compare separate staging and production allocations before and after
reserving a second project in a synthetic account. They check immutable
GitHub subjects, main protection, allocations and rejection of a reused
repository name. [Permission checks](../../templates/production/v1/foundation/tests/permissions.tftest.hcl)
limit service rollout status to the container workload's apply phase.

All nine [policy tests](../../templates/production/v1/foundation/tests/launch_test.rego)
passed with OPA 1.23.3. They include the closed recovery case for a missed
initialization. A different prior request, started job, edited target or
database change blocked the plan. No remote provider operation ran.

Before enabling ECS, review the [regional visibility limit](../../templates/production/v1/foundation/README.md#review-product-permissions-before-enrollment).
The new grant defaults off. Verify the administrative trust path,
effective grants and independent approvals, attempt a denied plan,
verify actual separation and capture a repeat no-change plan in the
selected account. These live checks remain open.

## Private sole-operator profile

The previous results describe the reviewed profile. The project owner
selected the [sole-operator procedure](../../templates/production/v1/sole-operator.md)
for private repositories. For T05c, collect the numeric repository and
owner identity checks, build run, scanned digest, authorized request and
exact HCP run. GitHub approval gates and artifact attestations are outside
this profile. Live proof of restricted writer access, phase permissions,
credential rotation, policy denial, independent neighboring workspaces and
the unchanged private preview remains pending.

## Public GptClaw foundation

The project owner selected the existing public repository to host the
[foundation workflow](../../.github/workflows/foundation.yml). Product
repositories remain private. For T05d, live verification of the administrative
trust path, sealed request binding, target identity, public log redaction,
exact HCP run and independent development and product permissions remains
pending. Record only opaque request IDs, run IDs and status publicly.
Keep private observations in the authorized private record.

On 21 December 2026, Terraform 1.16.5 formatting and validation passed
for both roots with 25 bootstrap and 35 foundation mock plans. The 30
production kit tests include simulated dispatch, policy refusal, exact
run confirmation, lost receipts and duplicate prevention for all three
management configurations. They reject changed private records, a different
target fingerprint and public product dispatch. The 30 workflow and project
skill checks passed separately. No provider writes or live secret bindings
were exercised.

## Administrative workflow

On 21 December 2026 the [management bootstrap](https://github.com/danielbardsley/gptclaw/pull/137)
merged. Its Terraform declarations need an independent administrative
caller. The [owner workflow](../../.github/workflows/foundation-bootstrap.yml)
connects that caller to the bootstrap root. The [runbook](../../templates/production/v1/bootstrap/administration.md)
defines the required authorization and recovery steps. The Dev host role
could identify itself but was denied a read of the HCP issuer. No role
permissions were changed in that check. This scoped-team path remains separate
from the initial Free setup below.

Terraform 1.16.5 formatting, backend-free initialization with the pinned
lockfile, validation and 39 mock plans passed. Separate fresh plans predicted
22, 24 and 25 managed resources for the three private input sets. These are
independent plans. Live incremental changes and the repeat plan remain
unverified. Five administrative adapter tests and 30 launch kit tests
passed offline. The workflow checks cover changed targets, mismatched
run IDs, forbidden plan actions and lost receipts.

Live T05e remains open. Verify the target and administrative authority,
inspect the actual issuer and effective grants, then measure plan and apply
results privately. Do not use host credentials or infer authority from
the presence of the workflow.

## Initial account on HCP Terraform Free

For [initial setup](../../templates/production/v1/initial/README.md), the
pinned Terraform CLI passed formatting, backend-free
initialization with read-only locks, validation and 22 mock plans across
both new roots. These cover temporary IAM user and assumed-role sessions,
the approved identity and issuer, permanent key rejection, expired or
incomplete sessions, phase grants and the account budget. Four additional synthetic checks on the packaged roots
accepted matching inputs and rejected an overridden region for each.
Ten administrative tests passed, including session policy scope, owner dispatch,
main-only environment rules, expiry, empty state, locked runs, configuration
binding, unexpected changes and a lost apply response. The 30 existing
launch kit tests passed separately.

On 21 December 2026 the [Free implementation](https://github.com/danielbardsley/gptclaw/pull/138)
completed two live runs. GitHub reported HCP `applied` against the exact
reviewed plan in each case. Both had zero changes, imports or destructions.

| Revision | Plan and apply receipts | Scope |
|---|---|---|
| [0a1450c](https://github.com/danielbardsley/gptclaw/pull/140) | [Plan](https://github.com/danielbardsley/gptclaw/actions/runs/50915407489) · [Apply](https://github.com/danielbardsley/gptclaw/actions/runs/50916232939) | 14 additions for bounded IAM trust and the separate foundation workspace |
| [54b9a30](https://github.com/danielbardsley/gptclaw/pull/141) | [Plan](https://github.com/danielbardsley/gptclaw/actions/runs/50918153898) · [Apply](https://github.com/danielbardsley/gptclaw/actions/runs/50918627350) | 2 additions for empty admission and the monthly account budget |

The project owner checked the role subjects, boundary and attachments via
read-only AWS inspection. The account plan checked its AWS role. The owner
confirmed private state, the budget and recipient, removal of both temporary
provider inputs, revocation of the temporary owners token, removal of the two
GitHub secrets and deactivation of initial dispatch. That exception ended.
Keep details and the dated access record private. Preserve both states.

T05f remains open for effective denials, independent apply identity evidence,
a repeat plan and observed budget alert delivery. Configuration alone cannot
prove email delivery. [SPEC-055](../055-project-enrolment/spec.md) proposes
the next checks. No product or public endpoint was deployed.

## Evidence still required

Every criterion remains open for the indicated trial or owner review.
Record the selected account and repository scope, approved effects, revision,
artifact digest and profile-specific build evidence, configuration hash,
times, sanitized GitHub and HCP run references, observations, cleanup costs
and owner disposition in the eventual product release record. Never copy
credentials, plan bodies or message content.

| Criterion | Current evidence | Next verification |
|---|---|---|
| PL-AC01 | Both assessments, source findings and invalid inventory tests | Have the operator prepare complete records against the selected products and compare the actual private behavior. |
| PL-AC02 | Terraform ownership checks, mandatory plan policy, signed publication templates and synthetic inventory | Match each created asset and provider observation to its runs. Confirm the scoped HCP policy outcome and repeat no-change plan. |
| PL-AC03 | Distinct workspaces, role allowlists, encrypted credential bindings, write-only inputs and local rotation tests | Verify actual IAM grants and denials, credential isolation, expiry, redaction and rotation in staging. |
| PL-AC04 | Regional and CloudFront mock plans, controlled browser access, wrong-digest and private-address probe rejection | Prove public DNS, TLS, origin denial, caching isolation, accepted and rejected clients from an approved external network. |
| PL-AC05 | Local migration ledger, initial deployment, retained upgrade, rotation and restore selection gates | Exercise interrupted migration and isolated RDS restore. Measure loss and recovery time. Verify preserved rows and fresh writes. |
| PL-AC06 | Capture, mocked SES delivery and feedback, duplicate handling and optional reply and receiving simulations | Verify a real controlled inbox, link, suppression, sending stop and development capture. Adopt a Terraform-managed receiving provider only if selected. |
| PL-AC07 | Simulated lost apply response, duplicate prevention, first-launch and prior-state gates, slot and recovery policy tests | Rehearse actual interruption, unhealthy candidate, withdrawal, compatible rollback and forward repair. Confirm live alarms and deployed identity. |
| PL-AC08 | Isolated materialization, preservation and eleven copied-project operator scenarios | Verify discovery in a fresh supported client, functioning private preview and a complete independent handover. |
| PL-AC09 | Two registrations, non-overlapping delegations, exact role names, quota, budget, repository and retired-ID rejection | Run two projects concurrently. Verify independent changes, access denials, retirement, retained costs and the unchanged first project. |

## Next authorized milestone

The project owner confirms administrative trust and selects the private
pilot repositories, account, region,
domain, test recipients, service objectives, spending limit and permitted
staging and recovery actions. Resolve missing provider support and limits
before the dependent operation. Start with the [registration runbook](../../runbooks/manage-production-projects.md)
and [first rehearsal](../../runbooks/rehearse-production-launch.md).
Keep the private host outside the serving path. Defer catalogue delivery
until merge, observed acceptance and owner approval.
