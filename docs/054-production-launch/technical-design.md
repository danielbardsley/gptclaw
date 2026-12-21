# TDD-054 — Production launch pattern

**In review** · 2026-12-20 · Owned by the project owner

[SPEC-054](spec.md) · [Tasks](tasks.md) · [Stage 15](../platform/sequence.md#15-add-product-specific-production-and-mobile-releases)

## From preview to a release

The [private project schema](../../schemas/project/v4.schema.json) requires
private ingress. The [web starter](../../templates/apps/releases/notes-postgres/1.2.0/web/next.config.ts)
and [API settings](../../templates/apps/releases/notes-postgres/1.2.0/api/src/fastapi_app/settings.py)
derive a project prefix. The [mobile binding](../../runbooks/manage-mobile-backends.md)
also enforces a private target. Keep all three contracts intact. The host
workflow cannot deploy a product. Use the [versioned kit](../../templates/production/v1/README.md)
in public GptClaw for the foundation and in each private product repository
for its own deployments. The [reference application](../../templates/production/v1/pilot/README.md)
uses controlled tester accounts. See [verification](acceptance.md) for the
limits of the offline and CI evidence.

Use three product-owned records, versioned independently of the development
manifest. Keep intended configuration under review in Git and link to bounded
observations from the release record. Validate records as data, never shell input.

| Record | Contents |
|---|---|
| Launch plan | Project owner and operators, audience, journey, public route and client matrix, access policy, data classes and retention, dependency replacements, load, availability, recovery time and data loss limits, monthly estimate and budget, support and alert destinations. Every unknown has an owner and next check. |
| Asset inventory | For each asset, logical ID, product, environment, provider, account or tenant, region, Terraform root and resource address, dependency order, workspace, authorized workflow, protection and retirement policy. Record the observed resource ID and creating GitHub and HCP run references separately. |
| [Release record](../../.agents/skills/gptclaw-release-promotion/assets/release-record.md) | Extend the [product contract](../../.agents/skills/gptclaw-release-promotion/references/release-contract.md) with launch-plan revision, environment configuration hash, migration fingerprint, prior state, exposure and mail modes, approval scope, run correlation and fresh checks. Carry unresolved operations across sessions. |

The readiness review walks source, manifests, tests, route tables and sanitized
configuration names. Compare them with observed preview behavior. For example,
map local uploads to protected object storage with retention and signed access,
and in-process timers to owned jobs with retry and duplicate handling. Require
an explicit decision for filesystem writes, queues, payments, webhooks, OAuth
callbacks, external sandboxes and any other stub. Missing support blocks the
affected product. Never default to a live provider or copy a development
environment file.

## One account, multiple projects

Use one account foundation and independent project environments. Adding
project B is a registration change plus B's own deployment. It does not fork
the foundation or run A's pipeline. Rehearse with two projects in one AWS
account. Apply the same pattern to production projects. Never assume that the
development host account is the approved target.

| Scope | Owns | Who may change it |
|---|---|---|
| Account foundation | Account-wide trust, shared DNS parents, regional policies, quota and network allocations, aggregate billing alerts and project registry | Dedicated foundation workflow and HCP workspace |
| Project enrollment | Immutable project ID, repository and environment bindings, delegated zones, workspace access, role boundaries and budget allocation | Foundation workflow, scoped to the reviewed registration |
| Project and environment | Service and release, network, data, secrets, mail identities, logs, alarms and domain records within the assigned zone | That project's enrolled workflow and environment-specific HCP workspace |

1. Reserve an immutable project ID, repository, regions, domains, sender
   identities, CIDR ranges, capacity and budget in a reviewed registry.
   Serialize reservations in the foundation workspace and recheck conflicts
   at apply. Derive names from project, environment and region with an
   account-specific suffix where required. Tag costs by project and
   environment and report shared costs separately.
2. For networked workloads default to a separate VPC per project environment
   with no cross-project routes. Isolate database, key and secret access.
   Delegate [DNS subdomains](https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/dns-routing-traffic-for-subdomains.html)
   or register an independently owned zone. Publish only approved non-secret
   foundation outputs to project workflows. No broad state sharing.
3. Constrain HCP access, IAM resources, role passing, trust, resource policies
   and [permissions boundaries](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_boundaries.html)
   by project and environment. Use tags and prefixes for discovery. Require
   independent access controls. Keep account-wide operations that cannot be scoped in the
   foundation. Enforce ownership in plan review and at the provider boundary.
4. Check regional [VPC capacity](https://docs.aws.amazon.com/vpc/latest/userguide/amazon-vpc-limits.html),
   load balancers, addresses, RDS, compute, certificate and
   [mail quotas](https://docs.aws.amazon.com/ses/latest/dg/quotas.html)
   before admission, including overlap during upgrades. Shared
   [sender reputation](https://docs.aws.amazon.com/ses/latest/dg/monitor-sender-reputation.html)
   and provider outages can still affect neighbors. Monitor aggregate health,
   cap each sender and pause the affected project. Block onboarding if the
   account cannot meet a workload's isolation or capacity needs.
5. Retire a project by withdrawing its routes and mail, protecting retained
   data and backups, reviewing the project-only removal plan, then releasing
   delegations and access via the foundation after dependency checks. Retain
   historical IDs. A project teardown must never destroy shared resources.

For example, the foundation registers `alpha` and `bravo` under separate
repositories. The `alpha-production` workspace owns `api.alpha.example.com`
and its service. The `bravo-production` workspace can release
`api.bravo.example.com` without access to Alpha's zone, database or state.
A request for Alpha's hostname from Bravo must fail before an apply.

## The only provisioning and deployment path

```text
product PR → reviewed commit on main → manual GitHub Actions dispatch
  → remote HCP Terraform plan → review of that run → apply by exact run ID
  → observe asset inventory, deployed digests and health → accept or recover
```

GptClaw supplies versioned examples and tests. Each product pins its own
Terraform, providers, modules and workflow revisions. Instantiate the same product root
with different reviewed inputs in independent staging and production HCP
workspaces. None shares host state. Use remote execution, no direct VCS runs
or automatic applies. Use a dedicated foundation root for new workspaces,
GitHub bindings and identity trust. It needs an existing administrative
workflow and HCP trust anchor. If absent, record the bootstrap gap and
design that path first.

The [administrative workflow](../../.github/workflows/foundation-bootstrap.yml)
can connect the existing GptClaw repository to an independently authorized,
remote HCP workspace with working directory `bootstrap`. This workflow
cannot grant itself authority. The operator verifies the starting identity,
policy grants, issuer and private inputs before using it. No development or
foundation identity may administer these roles. Each request binds the target
fingerprint, phase and Git revision to one HCP run. Establish the workspace and
roles before binding credentials, then bind one private foundation request.
Check the exact inventory inside HCP before confirmation. The adapter rejects
unexpected change counts, imports and deletions. Use [the administrative
procedure](../../templates/production/v1/bootstrap/administration.md) to
reconcile an interrupted operation before another request.

### First account on HCP Terraform Free

The [Free procedure](../../templates/production/v1/initial/README.md) uses
the same workflow and committed request format with an exclusive
`INITIAL_FOUNDATION` flag. No failure in another profile selects this one.
The project owner supplies an empty administrative workspace, a temporary
access window and a GitHub environment with a main-only branch rule.
Verify that rule, the owner and repository IDs, the current revision,
private input fingerprint and a maximum two-hour dispatch window before
using the approved target. Review other owner tokens, especially Dev
automation. Free grants owner access across the organization.

Use two minimal configurations instead of relying on delegated HCP teams
and mandatory policy sets for initial creation. In both cases require
private empty state, an exact archive and an additions-only plan. Compare
effective Terraform inputs with the uploaded file. The owner inspects
all planned resources in HCP. Aggregate counts alone cannot prove scope.

1. [Trust](../../templates/production/v1/initial/trust.tf) verifies the
   independent temporary AWS session and existing HCP issuer. It creates a foundation
   workspace and exact phase roles with a permissions boundary. Only the
   account budget is in scope. Remove temporary HCP provider and AWS
   access immediately after provisioning trust.
2. [Account](../../templates/production/v1/initial/foundation/account.tf)
   checks the dynamic plan role and creates the empty admission record
   and budget at the existing registry addresses. The apply role has no
   IAM authority. Revoke the temporary HCP owner token, remove the
   environment secrets and disable dispatch. Keep an independent record
   of inventory, effective permissions, cleanup and outstanding checks.

Future enrollment needs a separate change for durable delegation and plan
verification. Preserve the independent AWS identities, protected state
and existing registry addresses. No product may receive owner access.

No hand-created first production resource or inherited host bootstrap access.

| Terraform scope | Assets covered |
|---|---|
| Foundation | Project-specific GitHub variables, sealed credentials and any selected protections, HCP workspaces and variable bindings, OIDC trust, phase roles, project allocations and budgets |
| Project network and identity | VPC, subnets, security groups, egress, workload roles, application identity configuration and encryption keys |
| Service | Image repositories and access policies, clusters, task definitions, services, autoscaling, storage and policies, versioned static files, runtime configuration, jobs and migration triggers |
| Public entry | Domains and delegation where needed, DNS, certificate requests and validation records, listeners, routing, distributions, origin controls, rate and firewall rules |
| Data and communication | Secret resources and rotation, database instances and parameter groups, backups and restore targets, sender identities, mail DNS, receiving resources, mailboxes, event destinations and suppression controls |
| Operations | Logs and retention, dashboards, probes, alarm rules, notification routing, traffic withdrawal and release recovery configuration |

Each new production asset, including any external provider asset, must be
created by Terraform from GitHub Actions. Check provider support before
selection. Human consent, ownership checks and provider approvals can be
prerequisites. They confer no alternate creation path. An existing shared
dependency needs evidence of its Terraform ownership and approved use.
An import alone cannot prove compliant creation.

PR checks run without deployment credentials. Use pinned actions, minimal
token scopes and a separate dispatch for apply. GitHub submits
the reviewed configuration through the [HCP run workflow](https://developer.hashicorp.com/terraform/cloud-docs/run/api).
HCP assumes [phase-specific AWS roles](https://developer.hashicorp.com/terraform/cloud-docs/dynamic-provider-credentials/aws-configuration)
bound to the exact organization, project and workspace. The apply role cannot
modify itself or its trust. Runtime roles cannot administer infrastructure.
Keep production credentials off the development host, PR jobs and clients.

Serialize changes per product and environment. Before apply verify the current
commit, target, artifact set, plan age, expected changes and authorized HCP
run ID. Reject unexplained drift, unexpected replacements, expired review and
target changes. A replan requires review of its own changes. Keep state and
plan contents in HCP. The [mandatory OPA policy](../../templates/production/v1/foundation/launch.rego)
compares managed addresses, removals, drift, previous release and database
target inside HCP. Use the [policy evaluation API](https://developer.hashicorp.com/terraform/cloud-docs/api-docs/policy-evaluations)
to verify the non-overridable outcome tied to that run. The GitHub apply
identity never needs to download the full plan or administer the workspace. Publish only sanitized summaries and run links.
Reconcile declared addresses, plan changes and provider inventory after apply
and on a schedule. Investigate mismatches through a corrective PR.

CI builds and scans immutable inputs in an isolated build environment.
It pushes images only to that project's Terraform-managed ECR build registry
outside production. Terraform grants scoped pull-only access to the workloads
and pins the approved digest in each task definition. Retain deployed and
rollback digests. Terraform owns every production publication. For static
assets, declare exact versioned objects and checksums in Terraform. Fail if
production requires a copy that the selected provider cannot manage. Disallow
console edits, direct production writes by workflow steps, local applies, imperative
provisioners, image pushes to production, bucket sync and ad hoc DNS changes.
This applies equally to fixes, rollback and teardown. Runtime transactions
such as customer writes and sending a receipt occur inside the provisioned
application with scoped permissions.

Use AWS Secrets Manager for production, consistent with
[SPEC-026](../026-development-databases/spec.md). Prefer service-generated
values or verified [ephemeral inputs and write-only arguments](https://developer.hashicorp.com/terraform/language/manage-sensitive-data).
Bind only references to workloads. Rehearse rotation, workload refresh,
rejection of stale access and recovery without printing values.

### Choose the workflow per repository

Without an operator ID the reviewed profile retains its independent GitHub
environment reviews, protected branch and artifact attestations. For private
personal repositories use the [sole-operator procedure](../../templates/production/v1/sole-operator.md).
Select it independently at management bootstrap and project enrollment.
Require the numeric operator ID to equal the repository owner's ID, pin the
repository ID and omit reviewers and required checks. Terraform binds
repository variables and distinct per-phase repository secrets. It creates
no GitHub environments or branch rules for these entries. Both profiles
can share a registry without sharing deployment credentials or state.

For the sole operator, use the original successful container build run,
source tree, manifest and digest as build evidence. Omit attestations,
signatures and the release record's `gates` field. The build role trusts the
immutable GitHub subject for this repository on `refs/heads/main`. It can
push to the project build registry. Only HCP uses the AWS deployment roles.
The owner dispatches plan and then apply against the same current main
commit, request and target after reviewing that HCP run. The mandatory
HCP policy, cost, scan, backup and same-digest rehearsal checks still apply.

These checks rely on trusted workflow code. Any writer able to modify that
code can access repository secrets or change the checks. A repository-level
apply secret cannot enforce independent approval. Review repository write
access and installed apps before enrollment. Suspend use and rotate affected
credentials if that trust changes. Never infer a switch to this profile from
a failed protection or attestation check.

### Run the foundation from public GptClaw

Only the original GptClaw repository can use the
[public foundation procedure](../../templates/production/v1/sole-operator.md#manage-the-foundation-from-public-gptclaw).
The independent administrative workspace opts in with
`management.public_foundation = true`, repository ID `1358399482` and
operator and owner ID `8332832`. It sets `PUBLIC_FOUNDATION=true` and
pins the account, region, organization, workspace and workspace ID in
`FOUNDATION_TARGET_SHA`. The [workflow](../../.github/workflows/foundation.yml)
runs in `templates/production/v1` with `RELEASE_PROFILE=gptclaw-foundation`
and a fixed foundation target. It has no product or Dev deployment path.

Each public `environments/foundation/request.json` in that directory contains
only `request_id` and the canonical JSON fingerprint of the private object
with fields `release`, `config` and `workspace_id`. Limit its UTF-8 cleartext
to 32 KiB including whitespace. The approved issuer seals the private
object under the current repository Actions key. Administrative Terraform
binds it to `FOUNDATION_RECORDS` for each new request while retaining
the two phase credentials. Keep the public pointer and private binding
together through plan, apply and observation. Reconcile every outstanding
run before replacing the binding. Treat request IDs, run IDs and status as
public. Keep all private input data, inventories and provider details out
of public Git and Actions logs.

## Public addresses and client behavior

| Need | Proposed route | Reason and checks |
|---|---|---|
| Regional dynamic web or API | `app.example.com` or `api.example.com` → HTTPS Application Load Balancer (ALB) → private ECS/Fargate tasks | Default for uncached regional requests. Route exact hosts and paths, deny unexpected hosts, limit ingress to the listener and task traffic to the ALB. |
| Shared web origin, edge policy or global asset delivery | CloudFront → `/api/*` and dynamic pages to a protected ALB, immutable assets to a private origin | Select only for a documented need. Check protocol, region and timeout compatibility. Prefer a [VPC origin](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html) and prove direct origin access is blocked. |
| Static export | CloudFront → private S3 with [origin access control](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-restricting-access-to-s3.html) | Serve reviewed files only. Use hashed asset names and short-lived entry documents. Retain prior versions for rollback. |

Validate zone ownership and conflicts, TLS names and chain, expiry alarms and
renewal records before routing traffic. Use regional ACM certificates for ALBs
and [ACM in us-east-1 for CloudFront viewers](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/cnames-and-https-requirements.html).
Require HTTPS to origins. Save prior DNS values, TTLs and propagation checks.
Rehearse traffic withdrawal at the listener or edge while cached DNS persists.

Disable shared caching for APIs, session responses, redirects containing user
state and sensitive errors. Explicitly forward required methods, cookies, query
parameters, [authorization](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/add-origin-custom-headers.html)
and preflight headers. Test two identities on the same URL and an anonymous
request. Allow caching only for reviewed public content.

Build the release for the public path once. Prefer relative API URLs or a
versioned, public runtime configuration so staging can use identical bytes.
Verify links, redirects, assets, OpenAPI paths, callback allowlists, cookie
scope, CSRF protection, CORS and rate limits. Test anonymous and cross-user
denials and redact sensitive request fields. Verify any supported native client
against its explicit public API profile and retained client contract. Keep
store submission separate.

## Database transition

1. Size RDS PostgreSQL from engine and extension compatibility, latency,
   connection and storage limits, growth and failover objectives. Record the
   Multi-AZ decision, maintenance window, backup retention and cost. Use
   [private subnets and scoped security groups](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_VPC.WorkingWithRDSInstanceinaVPC.html),
   no public endpoint exposure, encryption at rest, [verified TLS](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html),
   deletion protection and separate admin, migrator and runtime roles.
2. A first deployment verifies an empty target and applies reviewed migrations
   and essential reference data only. For upgrades retain the
   [migration gates](../045-database-migration-gates/spec.md). Bind a recent
   restore-tested backup and migration digest to the source, target and schema
   generation. Test the previous client. Expand first, switch clients, then
   review destructive cleanup as a separate later change.
3. Terraform declares a versioned migration task and its
   [one-time schedule](https://docs.aws.amazon.com/scheduler/latest/UserGuide/schedule-types.html)
   under a restricted execution role. Use a database lock and migration ledger
   to reject stale, concurrent or repeated work. Require the observed schema
   and successful application checks before a separate traffic change.
   A partial operation blocks readiness and further migration until reconciled.
4. Monitor capacity, connections, latency and backup freshness. Rehearse
   [point-in-time restore to a new instance](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html)
   through the same pipeline. Verify known rows, integrity and writes, measure
   elapsed time and the recovery point. Reconcile later writes and obtain scope
   for any loss before switching the connection. Retain the source and backups.

## From a capture inbox to real mail

Classify each flow before choosing a provider. A fake inbox may be displaying
outbound messages, simulating incoming mail, or both.

| Flow | Production replacement and proof |
|---|---|
| App sends a receipt, invitation or reset | Propose Amazon SES with a verified sending identity, scoped sender permissions, confirmed [regional production access and quotas](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html), DKIM, SPF for the envelope domain and [DMARC alignment](https://docs.aws.amazon.com/ses/latest/dg/send-email-authentication-dmarc.html). Inspect authentication results and follow the correct public link in a controlled inbox. |
| A person answers replies or support requests | Provision a monitored mailbox or alias at a Terraform-supported provider. Declare owner, access, retention and reply address. Check existing MX records and verify a round trip without disrupting other mail. |
| The app processes incoming messages | Use a dedicated receiving domain and [receipt rules](https://docs.aws.amazon.com/ses/latest/dg/receiving-email-concepts.html) where supported. Validate event source and recipient, isolate untrusted content and attachments, apply size and retention limits and deduplicate delivery. Test a rejected and an accepted message. |

Use separate capture, restricted test and production configurations. Fail
startup on an unsafe combination. Do not deploy capture UI, test tokens,
queued fixtures or recipient overrides to production. Start with sending off,
then permit only controlled recipients until the approved cutover. Use a
durable message key, bounded retries and reconciliation for ambiguous sends.
Process authenticated [bounce and complaint events](https://docs.aws.amazon.com/ses/latest/dg/monitor-sending-activity-using-notifications.html)
idempotently, suppress affected recipients, alert on thresholds and test the
send stop switch. A provider acknowledgment alone cannot prove receipt.
Quarantine unsent work during recovery. Already delivered mail cannot be recalled.

## Runbooks, skills and release gates

The [operator procedures](../../runbooks/assess-production-readiness.md) share the product records above. Each gives
inputs, roles, scoped actions using the actual reviewed workflow, expected
observations, time limits, stop conditions, recovery and a sanitized handover.
Ship portable copies with the applicable skills.

| Runbook | Operator sequence and exit condition |
|---|---|
| `assess-production-readiness.md` | Inventory the app, remove demo access, price the target, map assets, review security and choose a real journey. Exit with a reviewed launch plan and explicit blockers. |
| `manage-production-projects.md` | Reserve an ID, allocate capacity and delegate limited access through the foundation. Verify the new project's boundaries and unchanged neighbors. For retirement, protect retained data, remove only approved resources and reconcile shared ownership. |
| `rehearse-production-launch.md` | Provision isolated staging, bind secrets, DNS, RDS and mail, deploy without customer traffic, exercise the journey, alerts and recovery. Save actual evidence for the same candidate. |
| `launch-production.md` | Verify a known empty target or existing baseline. Plan and apply infrastructure with traffic and sending closed, verify readiness, enable approved routes and mail in bounded stages, observe the public journey and decide acceptance. |
| `promote-production-release.md` | Compare with the deployed version, review compatibility and backup, apply the exact release, shift traffic and observe through the agreed window. Record the prior digest and current outcome. |
| `recover-production.md` | Stop further rollout, isolate affected traffic and sending, identify actual state, select an authorized compatible rollback, forward fix or restore and prove recovery. Preserve evidence, data and unrelated services. |

Use [readiness](../../.agents/skills/gptclaw-production-readiness/SKILL.md)
for assessment and interpretation without provisioning. Use
[release promotion](../../.agents/skills/gptclaw-release-promotion/SKILL.md)
for authorized product changes. The first-launch exception requires observed
empty history, a closed route, disabled sending and tested withdrawal.
Unknown history blocks dispatch. Upgrades require the prior immutable artifact.

[Explicit selection](../../runbooks/manage-project-templates.md#production-skills)
adds both complete packages through the [SPEC-052](../052-project-journey-skills/spec.md)
inventory, hashes and local references. Preserve adaptations on adoption.
Reuse journey verification and handover. Neither installation nor record
preparation authorizes a dispatch.

Every operation has a fixed input schema, one request ID, GitHub and HCP run
IDs, a polling deadline and a lookup for a lost receipt. Reconcile before
retry. If ambiguous, report unknown and stop. Honor existing exact approval,
retain existing protections and separate authorization for infrastructure,
public traffic, unrestricted transactional sending and data-changing recovery.
Do not cancel another run.

Before cutover set numeric limits for error rate, latency, capacity, mail
failures and observation duration. Test alert delivery and assign a responder.
A successful apply leaves the release unverified. Compare observed digests and
configuration with the record, probe approved external HTTPS routes, check
access denials and repeat the real journey with authorized test identities.
Use a separate target-restricted probe, preserving the private smoke adapter.
Failed health or missing evidence prevents acceptance.

For container upgrades, create a second service and target group with no live routes.
Keep candidate consumers, timers and senders paused. Check readiness through
the restricted test path while the current version serves customers. If a
check fails, leave that route in place. Use a separately reviewed Terraform
change to switch traffic and transfer worker ownership with a single active
consumer group and duplicate protection. Drain the old version after the
observation window.

On first-launch failure withdraw routes, stop sends and preserve new writes.
On upgrade, restore the previous release only if compatible with current
schema and clients. Otherwise isolate and roll forward or pursue the verified
restore plan. All asset changes use the same Terraform path. Verify service,
data, mail and alarms after recovery. Record timestamps, versions, run links,
outcomes, unresolved work and owner without raw logs, message bodies, action
links, personal data, credentials, state or saved plans.

## Verification and traceability

Follow [engineering standards](../../templates/projects/engineering/README.md)
and [quality gates](../../runbooks/manage-project-quality.md). For a product
with the [quality contract](../../templates/apps/releases/notes-postgres/1.2.0/quality.json),
use `python3 checks/gptclaw_quality.py verify --engine podman` locally and
`python3 checks/gptclaw_quality.py verify --engine docker` in isolated CI.
Require frozen dependencies, formatting, lint, strict types, tests, build,
security and the CI `required` result where configured. The sole-operator
profile adds no GitHub required checks. Retain Python critical module coverage
of at least 80% statements and branches, API compatibility, migration,
accessibility and performance checks where applicable. Custom stacks must
map equivalents and record gaps, owner, rationale and review disposition.
Store delivery and device testing are outside this web pilot.

For new roots require pinned Terraform formatting, backend-free initialization
with the lockfile read-only, validation, mock tests and workflow policy tests.
Reject direct deploy steps, incomplete ownership and secret leakage. Only the
isolated rehearsal can prove actual provider behavior. The project owner
must resolve missing provider capabilities, foundation trust, pilot identities
and operating targets before the dependent trial.

| Requirements | Design evidence | Tasks | Acceptance |
|---|---|---|---|
| PL-01, PL-09 | Assessment, package selection and independent use | T03, T04, T11 | PL-AC01, PL-AC08 |
| PL-02, PL-03 | Terraform inventory, profile and identity tests | T05, T05c, T05d, T06, T09, T10, T11 | PL-AC02, PL-AC03, PL-AC07, PL-AC09 |
| PL-04 | Ingress, clients and authorization | T06, T07, T08 | PL-AC04, PL-AC06 |
| PL-05 | Migration and measured recovery | T07, T08, T09 | PL-AC05, PL-AC06 |
| PL-06 | Delivery and receiving tests | T07, T08, T09 | PL-AC06 |
| PL-07, PL-08 | Approval, release observation and recovery | T05, T05c, T08, T09, T10, T11 | PL-AC02, PL-AC05, PL-AC07, PL-AC09 |
| PL-10 | Shared account registration, lifecycle and isolation | T03, T05, T05c, T05d, T10 | PL-AC09 |
