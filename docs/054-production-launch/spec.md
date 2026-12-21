# SPEC-054 — Taking a private application to production

**In review** · 2026-12-20 · Owned by the project owner

[Technical design](technical-design.md) · [Tasks](tasks.md) ·
[Production catalogue](../platform/features.md#16-production-promotion) ·
[Platform architecture](../platform/architecture.md#63-production-data-plane)

## Outcome

An operator can take a working application on the private EC2 host, identify
what must change, rehearse the release and launch it at a product-owned HTTPS
address. A customer can use the application from outside the tailnet, reopen
saved work and receive the intended email. The developer can keep using the
private preview with synthetic data and captured mail throughout.

Two requirements come from the project owner. **All production assets must be
created through Terraform initiated by GitHub Actions**, with remote plans and
applies in HCP Terraform. **One AWS account must support multiple independent
projects.** Adding a product must preserve running products and their data.

The project owner authorized implementation on 2026-12-20. Live provisioning,
public exposure, real mail delivery and promotion remain separately scoped.

## Scope of the [launch kit](../../templates/production/v1/README.md)

- A shared account foundation and a repeatable way to register the next
  project. Each project has its own release schedule, Terraform state, access
  controls, endpoints, storage, operating limits and recovery path.
- A versioned production pattern with a product launch plan, an asset inventory,
  reusable Terraform and workflow templates, and a worked example. Each
  adopting product owns its reviewed configuration, infrastructure and release
  history. The development host stays private and outside the serving path.
- Operator runbooks for app assessment, project registration and retirement,
  staging rehearsals, first launch, later releases and recovery. A new readiness skill guides
  adoption. The [release skill](../009-release-promotion-skill/spec.md) handles
  authorized promotion through an established product pipeline.
- A first reference application with a web client, API, RDS PostgreSQL and
  transactional mail. API-only and static sites can omit unused services.
  Mobile clients can consume the public API without changing private bindings.
  Mobile store distribution, bulk marketing, a general incident-access system
  and moving live customer datasets need separate scope.

This selects reusable parts of PRD-001–009 and adds PRD-011 for application
email and PRD-012 for multi-project account infrastructure. SEC-008 and
SEC-010 inform the access and launch review. Product selection, availability
targets, cost and permission to go live remain product decisions. Existing
projects opt in through a reviewed change.

## Public GptClaw and private products with one operator

The project owner selected a [sole-operator profile](../../templates/production/v1/sole-operator.md).
Use the existing public GptClaw repository for the account foundation.
Its [dedicated workflow](../../.github/workflows/foundation.yml) can manage
only the foundation. Each product keeps its own private personal repository,
workflow, workspaces and credentials. No new management repository is needed.
The existing administrative trust path supplies the foundation. Development
keeps its private access, identities, state and data.

Commit only an opaque request ID and fingerprint as the public request
record. Keep account details, private registrations, asset inventory and
inputs out of public Git and logs. Administrative Terraform binds the sealed
record to the repository for each request. Request IDs, GitHub and HCP run
IDs and status are public. This decision authorizes no live deployment.

For this profile, omit new GitHub branch protections, required checks,
environments, independent reviewers, approval flags, signing and artifact
attestations. The project owner checks the plan and dispatches apply for
that exact run. Anyone who can change workflows can use repository secrets.
Use this profile only while the owner trusts every writer with that access.
The existing reviewed profile remains available for teams and static sites.
Do not silently switch existing enrollments or remove existing protections.

### Initial trust on HCP Terraform Free

For the [initial account setup](../../templates/production/v1/initial/README.md)
only, the project owner permits one temporary HCP owner token in a dedicated
GitHub environment restricted to the main branch. Free cannot delegate the
required workspace permissions to separate teams. The exception covers
first creation of foundation trust and an empty registry with an approved
account budget. GitHub Actions initiates both remote Terraform plans and
confirms each exact run. Do not use this credential for a product.

The project owner creates the empty administrative workspace and connects
temporary access. Verify any temporary provider inputs separately. Disable
the path and revoke access after initial setup or on interruption. Preserve
the existing HCP organization, development workspace and AWS identities.
Operation beyond initial setup requires a separate scoped design and review.
The first two runs cannot establish product isolation or launch a product.

## First demonstration

In an authorized isolated staging environment, a tester signs in from outside
the tailnet, submits a synthetic request through the web UI, receives one
receipt in a controlled real inbox and follows its HTTPS link to the saved
request after signing in again. A second user cannot read it. The same change
in development still reaches only the capture inbox. Use a different named
journey for a product with a different purpose.

Next, onboard a second project into that same account while the first is
running. Rehearse an upgrade and a failed release on the new project while
checking the first independently. A rehearsal qualifies the pattern for review. Each
product still needs its own launch evidence.

## Requirements

| ID | Required outcome |
|---|---|
| PL-01 | Inventory the actual app, public audience, principal journey, clients, routes, jobs, files, data, secrets and external integrations. Map each development dependency to its production replacement, removal or justified omission. Flag mocks, demo access, localhost and private-only assumptions. Unresolved dependencies block the affected launch. |
| PL-02 | Every production asset has a committed Terraform owner and an authorized GitHub Actions path to HCP Terraform. Cover bootstrap, provisioning, releases, changes, recovery and retirement, including third-party resources. Reconcile planned and observed assets. Block unmanaged resources and manual or scripted provisioning outside this path. |
| PL-03 | Separate development, staging and production networks, state, identities, credentials, data and limits. Restrict production changes to the enrolled workflows and identities. Use scoped runtime identities and rotatable production secrets. Keep secrets out of client bundles, Git, state, logs and evidence. |
| PL-04 | Publish only intended routes at owned names with validated DNS, TLS, renewal and rollback. Choose direct regional ingress or CloudFront per workload. Keep origins protected, private responses out of shared caches and admin, debug and test surfaces closed. Verify authentication, authorization, client configuration, allowed origins and abuse controls before opening traffic. |
| PL-05 | For relational state, provision private encrypted RDS PostgreSQL sized for the workload. Define availability, maintenance, monitoring, retention, deletion protection, recovery time and tolerable data loss. Prove initialization, compatible upgrades, restore and safe interruption. Never promote development volumes, dumps, seeds or credentials. |
| PL-06 | Replace fake mail with authenticated transactional delivery and, when needed, a monitored reply inbox or application receiving route. Verify sender, recipient controls, public links, delivery, suppression, retries and a stop switch. Keep capture local to development and restrict rehearsal recipients. No test backlog can reach customers. |
| PL-07 | Build immutable artifacts once. Test and scan them. Verify the original build run for a sole operator or require attestations for the reviewed profile. Rehearse the same digests with separate configuration. Bind approval to the product, target, commit, artifacts, configuration, reviewed Terraform run and intended effects. Reconcile interrupted operations before retrying. |
| PL-08 | Distinguish first launch from an upgrade. Before cutover, review security, privacy, capacity, cost, health thresholds, alert ownership, backups and a rehearsed recovery path. Verify deployed identity and the real journey after cutover. On failure contain traffic and mail within authorized scope, retain data and verify recovery. |
| PL-09 | Deliver portable runbooks and opt-in project skills that guide a fresh operator from assessment to handover. Report missing prerequisites and safe next steps. Keep planning, execution, evidence and owner acceptance distinct. Preserve existing projects and their private workflows. |
| PL-10 | Onboard, deploy, update, recover and retire individual projects in one AWS account. Give account-wide assets a single owner. Reject naming, network and DNS collisions, inadequate quota headroom and unauthorized cross-project access. No project may change shared foundations or another project's resources, read its state, secrets or customer data, or require a coordinated redeploy. |

## Acceptance

| ID | Evidence required for the reusable pattern | Requirements |
|---|---|---|
| PL-AC01 | A fresh operator produces a launch plan for the reference app and a second, static-only fixture. Deliberately retained preview URLs, fake mail, demo routes and unowned storage are flagged. The static plan provisions no API, RDS or mail. | PL-01, PL-09 |
| PL-AC02 | Every asset, including release targets and static objects, maps to a Terraform resource, workspace, workflow and run. Only the build registry receives CI pushes. Reconcile the staging inventory and a repeat plan showing no unintended changes. Negative cases for manual provisioning, direct deployment step, unmanaged DNS or mail asset, wrong workspace, drift and unapproved replacement stop before mutation. | PL-02, PL-07 |
| PL-AC03 | PR and development jobs receive no deployment credentials. In the reviewed profile prove those identities cannot deploy or read production secrets. For a sole operator, verify repository IDs, visibility and owner. Restrict public GptClaw to the foundation, reject other actors, refs or mismatched private records, and record who can change workflows. Verify public logs omit private inputs. Test role isolation, rotation and redaction. Client bundles, reports and sanitized plan checks expose no test secret. | PL-03 |
| PL-AC04 | External HTTPS and certificate checks, permitted and denied requests, browser and supported client tests pass. Exercise both direct and CloudFront routing in tests. On the selected live path prove route isolation, no cross-user cache leak and no unintended origin access. | PL-01, PL-04 |
| PL-AC05 | On isolated RDS, initialize empty, upgrade with retained synthetic rows and a previous client, refuse a wrong backup, interrupt a migration and restore to a separate target. Verify reads and writes and compare measured recovery time and data loss with declared limits. | PL-05, PL-08 |
| PL-AC06 | The first demonstration passes with independent inbox observation. Confirm no duplicate on retry, correct reply routing where selected, rejection of unapproved recipients, bounce and complaint suppression, stopped sending and no delivery from development. | PL-04, PL-05, PL-06 |
| PL-AC07 | An isolated rehearsal shows one authorized dispatch despite a lost receipt, the exact staged digests and a successful upgrade. Reject mismatched build evidence, changed digests, stale plans and unknown prior state. Exercise failed readiness with the current release still serving, first-launch withdrawal and data-compatible recovery with observed service, data and alert outcomes. | PL-02, PL-07, PL-08 |
| PL-AC08 | In a fresh project session, the operator follows the packaged runbooks and skills without the GptClaw checkout. Demonstrate preparation with no side effects, blocked dispatch, resumption and a handover identifying remaining decisions. Verify private preview still works. | PL-01, PL-09 |
| PL-AC09 | Run two staging projects concurrently in one AWS account. Show distinct endpoints, roles, workspaces, protected data and cost attribution. Refuse duplicate ownership, quota exhaustion and cross-project access. Upgrade, recover and retire one authorized fixture. Verify the other's identity, health, data and permissions remain intact and its Terraform plan has no changes. | PL-02, PL-03, PL-08, PL-10 |

## Decisions and completion

The reference defaults are ECS on Fargate, RDS PostgreSQL and Amazon SES, with
CloudFront where justified. Before a live rehearsal the project owner selects
the pilot repositories, shared account, region, domains, test mailboxes,
budget, service objectives and permitted operations. Until then use synthetic
fixtures and leave live evidence pending.

Mark the reusable scope Delivered only after reviewed implementation merges,
all nine criteria pass and the project owner accepts the evidence. A product
launch additionally requires its own approved plan, exact promotion and public
exposure scope, live checks and acceptance in that product's release record.
