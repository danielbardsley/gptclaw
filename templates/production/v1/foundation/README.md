# One account foundation for independent projects

For a new account foundation on HCP Terraform Free, follow the
[initial setup](../initial/README.md). The procedure below requires an
independent administrative path and support for scoped teams and policies.

Use a dedicated workflow and HCP workspace for each approved account
foundation. Public GptClaw can host the workflow for this account. Manage
the whole registry in that workspace. Adding
a project changes the registry once and creates a new set of independent
product targets. Existing products keep their own state and release schedules.

## Prerequisites

Use the [administrative bootstrap](../bootstrap/README.md) to prepare the workspace and GitHub bindings.
Require an existing authorized management path with evidence of Terraform
creation from GitHub Actions. Verify the account, parent hosted zone, HCP
organization, management repository and GitHub owner. Confirm the trust
anchor can manage the selected scoped resources without modifying its own
identity. The development host pipeline cannot bootstrap this root.

Install the [kit](../README.md) using the selected management profile.

- For a [sole operator](../sole-operator.md), use the existing public
  GptClaw [foundation workflow](../../../../.github/workflows/foundation.yml)
  and [private records](../sole-operator.md#manage-the-foundation-from-public-gptclaw).
  An existing private management repository can still use the owner
  workflow. Review every writer and installed app before binding credentials.
- For independent reviewers, require protected main and separate
  `foundation-plan` and `foundation-apply` environments. Bind `HCP_ORG`,
  `HCP_WORKSPACE`, `HCP_WORKSPACE_ID`, `FOUNDATION_ACCOUNT`,
  `FOUNDATION_REGION` and phase-specific `HCP_TOKEN` through bootstrap.

Use API-driven remote execution with working directory `foundation`,
Terraform 1.16.5 and auto-apply off.
Supply provider credentials from the approved management workspace with
separate planning and applying rights. Check the providers in
[versions.tf](versions.tf). Stop on missing provenance, unsupported profile
requirements, incompatible remote execution or unavailable credential issuance.

## Require plan policy before apply

Use an HCP organization with [OPA policy enforcement](https://developer.hashicorp.com/terraform/cloud-docs/policy-enforcement/define-policies/opa).
The external management path must install [launch.rego](launch.rego) with
query `data.gptclaw.deny` in a mandatory, non-overridable policy and set both
named `gptclaw-foundation-v1` scoped to the foundation workspace. The
[foundation configuration](policy.tf) installs the same policy under
`gptclaw-launch-v1` exclusively for enrolled product workspaces. Check the
selected OPA runtime supports Rego v1 and qualify policy updates in isolation.
Protect the management policy independently of the resources it governs.

The workflow supplies `launch_review` with the reviewed addresses and scope.
The policy checks the actual plan in HCP. Before confirmation the apply job
requires a unique passed mandatory outcome for the exact run from the
[policy evaluation API](https://developer.hashicorp.com/terraform/cloud-docs/api-docs/policy-evaluations).
A missing, overridden, failed or ambiguous outcome blocks confirmation.
Keep the [full plan](https://developer.hashicorp.com/terraform/cloud-docs/api-docs/plans#retrieve-the-json-execution-plan)
inside HCP. The apply team needs no workspace administration for that download.

For an existing database the policy blocks initial migrations. To
correct a missed dispatch the application must supply the previously
applied initialization request ID in its deployment output. The new
review needs a fresh request ID, a closed recovery window and a
verified missed schedule. The only permitted change is replacement of
that schedule with the same target, artifact and migration manifest.
The operator must confirm that no task ran and the database is empty.
An unknown outcome or an older implementation without this evidence
requires separate investigation.

## Review an enrollment

For public GptClaw, prepare both records **outside Git** in a private
directory. Commit only [the request ID and fingerprint](../sole-operator.md#manage-the-foundation-from-public-gptclaw).
For an existing private management repository, use `environments/foundation/`
inside that repository. Work from the kit root for the commands below.

1. In `config.json` put a single `registry` object
   shaped like [the two-project fixture](tests/registry.json). Use immutable
   IDs of 3–12 lowercase letters or digits starting with a letter. Reserve one
   repository per project. Choose an owner ID or independent reviewer
   IDs as described [below](#protect-the-enrolled-source). Reserve a distinct
   child DNS label and canonical `10.x.0.0/16` per environment. Include
   existing network reservations by covering every overlapping /16. Check
   existing delegations, TLS names and the derived `notify` sender namespace
   outside this registry as well. Prove ownership before declaring either
   OIDC issuer pre-existing. Only one root can create an account issuer.
2. Supply unallocated capacity after subtracting unrelated workloads, service
   overhead and safety margins. Define peak reservations in matching units,
   including simultaneous slots, NAT addresses, standby and restore instances,
   certificates, regional mail and failure recovery. Include account-wide
   service limits and costs. The admission checks compare declared reservations
   with these inputs. Verify actual quotas independently before apply. Confirm
   the `Workload` cost allocation tag is active, reconcile shared charges and
   confirm each subscription with its intended recipient. Budgets are alerts.
3. Set `static = true` for a private S3 site to get a dedicated origin access
   control. For PostgreSQL set a positive `secret_generation` and bind the
   matching `database_inputs["<project>-<environment>"]` through the existing
   protected secret service. See [database credentials](../product/README.md).
   Leave the generation at zero when omitted. Examples contain no credentials.
4. In `release.json` set exactly `version` (1), `workspace`, `request_id`,
   `config_sha256`, `assets` and `replacements`. For `config_sha256` run
   `python3 -B launch.py fingerprint /private/path/config.json` with the
   actual config path. The public request fingerprint separately covers
   both records plus `workspace_id`. List all desired managed Terraform
   addresses including indices in `assets` and every authorized destroy or
   replacement address in `replacements`. Include unchanged resources.
   For example, the project entry for alpha includes
   `tfe_workspace.app["alpha-staging"]` and
   `aws_iam_role.phase["alpha-staging-plan"]`. Reconcile the inventory with
   a protected plan. A correction requires a new commit and plan.
5. Follow the kit's plan, review, apply and observe procedure for the
   foundation. The public workflow fixes its target. Only the private
   `launch.yml` needs `target=foundation`. Check neighboring projects
   before and after.
   Require no unintended changes to their workspaces, identities, storage,
   DNS, active digests, health or data markers. Obtain a repeat no-change
   plan. Release only the new target's entry from `registrations` to that
   product and verify its `REGISTRATION_SHA` value. For a sole operator
   use the corresponding `STAGING_` or `PRODUCTION_` prefix.

## Protect the enrolled source

Choose the profile per project. A [sole operator](../sole-operator.md) uses a
private personal repository. Set `projects.<id>.operator_id` equal to
`github_identity.owner_id` and supply `github_identity.repository_id`.
Omit `reviewers` and `github_identity.required_checks`. Verify the exact
build role subject
`repo:OWNER@OWNER-ID/REPOSITORY@REPOSITORY-ID:ref:refs/heads/main`.
This profile creates no branch rules or environments and requires no
artifact attestations. Review the original build run and immutable digest.
Leave existing projects' protections and workflow choices intact.

### Reviewed profile

Omit `operator_id` and supply numeric independent reviewer IDs.
For an immutable [GitHub OIDC subject](https://docs.github.com/en/actions/reference/security/oidc),
set the project's `github_identity` to the numeric repository and owner IDs
and verify the effective claim format. The build role trusts exactly
`repo:OWNER@OWNER-ID/REPOSITORY@REPOSITORY-ID:environment:build`. A new
owner needs a reviewed re-enrollment. Omit the object only for an
existing repository that still uses legacy name-only claims. Never allow
both forms as a fallback.

Where this foundation owns main protection, specify `required_checks`
inside that object. Verify the checks have run under the exact names.
The [rule](repository.tf) enforces current status checks, an independent
review after the latest push, administrator enforcement and no force pushes
or branch deletion. If protection is managed elsewhere, omit the list and
review the existing protection independently. Do not replace an existing
rule or commit this opt-in without owner approval. Verify plan support
for [reviewers](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)
and [artifact attestations](https://docs.github.com/en/code-security/getting-started/github-security-features)
before committing the enrollment. For a private repository, this reviewed
workflow's attestations require Enterprise Cloud. See the [synthetic enrollment](tests/enrolled-api.json).

## Review product permissions before enrollment

The account operator reviews [deployment roles](identity.tf), [service
policies](services.tf) and their [mock plans](tests/permissions.tftest.hcl).
A successful mock plan cannot prove IAM decisions in the target account.

- **Regional visibility.** Container projects need the [provider task
  lookup](https://github.com/hashicorp/terraform-provider-aws/blob/v6.68.0/internal/service/ecs/task_definition.go#L747).
  [ECS DescribeTaskDefinition](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ecs.html)
  has no resource-level permission. Both project phases can see task
  definitions throughout the account in the enrolled region, including
  other projects' plaintext task settings. Use secret references throughout
  the region. Approval is per environment. After independent review,
  explicitly set `regional_task_metadata = true` for each ECS environment.
  The default is false and static environments cannot enable it. If the
  visibility is unacceptable, stop ECS enrollment. This permission
  grants no secret value, task execution or cross-project mutation.
- **Deployment status.** Only the container apply role reads its own
  service and service deployment records while the [provider waits for
  steady state](https://github.com/hashicorp/terraform-provider-aws/blob/v6.68.0/internal/service/ecs/service.go#L2133-L2216).
  Match the [service and deployment ARNs](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ecs.html)
  against the enrolled region, account, cluster and service prefix.
- **Certificates.** [ACM RequestCertificate](https://docs.aws.amazon.com/service-authorization/latest/reference/list_acm.html)
  has no resource ARN at request time. Require the workload tag, DNS
  validation and a nonempty list of names all under the delegated zone.
  The application database profile requests regional certificates only.
  The original edge-capable profiles also support the viewer region.
- **Networking.** For [tagged security group rules](https://docs.aws.amazon.com/service-authorization/latest/reference/list_ec2.html)
  check the existing group's workload tag separately from the new rule's
  request tag. Verify [WAF association permissions](https://docs.aws.amazon.com/waf/latest/developerguide/security_iam_service-with-iam.html)
  on the exact regional ALB name. Both phases may inspect that association.
  Only apply can create it. Require separate retirement review for removal.
- **Role cleanup.** During [role deletion](https://github.com/hashicorp/terraform-provider-aws/blob/v6.68.0/internal/service/iam/role.go#L483)
  the provider [lists instance profiles](https://docs.aws.amazon.com/service-authorization/latest/reference/list_awsidentityandaccessmanagementiam.html).
  Apply can check only its environment's workload roles. An unexpected
  attachment blocks cleanup. No permission to detach a profile is supplied.

## Bind database credentials for an application

Choose the profile per environment in `registry.projects`. The existing
receipt pilot defaults to `database_profile = "pilot"` and still requires
the `users` directory. For an API that manages its own accounts, set
`database_profile = "application"` and a positive `secret_generation`.
Supply only distinct `runtime` and `migrator` credentials of at least 32
characters each through the existing protected `database_inputs` source.
The [binding](bindings.tf) writes those two fields to that workspace only.

Use the application profile with a product root adapted to that same
two-field contract. Remove the pilot user secret, its grants and task
references in the product repository. Keep authentication in the API.
The [unmodified receipt example](../product/README.md) requires its own
pilot profile. For an existing enrollment, review any profile change
with a new secret generation, the matching product rollout and recovery
plan. Do not rotate a neighbor's credentials.

A production workspace can remain independently enrolled after an
isolated rehearsal. Keep the evidence for the exact artifact and follow
[retirement](#retire-a-project) for the temporary resources. Removing a
registry entry alone cannot retire protected resources.

## Connect the protected credentials

[Workspace enrollment](workspaces.tf) creates distinct HCP plan and apply
teams and OIDC roles. First enroll without new credentials. For each phase,
the existing authorized issuer must provision a scoped, expiring credential
for its own HCP team through the reviewed management path. A sole operator
uses the destination repository Actions public key and phase-specific
[repository secrets](../sole-operator.md#enroll-the-owner-through-terraform).
The reviewed profile uses each protected GitHub environment's public key
and `HCP_TOKEN`. Require a separate reviewed foundation run for the
[secret bindings](bindings.tf). The protected HCP input `sealed_phase_tokens`
maps each `<project>-<environment>-<phase>` to `key_id` and `ciphertext`.
Preserve current bindings for all other phases and projects. The encrypted
provider field keeps cleartext out of Terraform state. Never put even sealed
values in the committed records or reports. Verify rotation, expiry and revocation.

This kit does not supply the account's initial management trust or a token
issuer. If the issuer cannot meet the Terraform creation and secret-handling
contract, leave the credentials unbound and block deployment. Prove the phase
permissions support the required run, archive and plan checks without granting
broad state access. Verify API denials across projects, HCP workspace data
boundaries, tagging conditions, service-linked roles and the workload role
boundary on the actual isolated target. Never add wildcard administration
to resolve a denial.

## Retire a project

Withdraw traffic, disable delivery and retain data and recovery access before
any removal. Review the product removal plan first, followed by a separate
foundation change releasing only authorized reservations and grants. Workspaces,
zones, registries and trust have deletion guards. Leave retained entries under
management. Removing a protected resource requires its own reviewed retention
decision and targeted Terraform change. Reserve released IDs in `retired`.
Recheck neighbors, active grants, retained assets and ongoing costs.

## Verify declarations

Run these from this directory with the pinned Terraform executable. Tests
use mocked providers and synthetic registrations. OPA 1.23.3 runs the policy tests.

```sh
terraform fmt -check -recursive
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
terraform test
opa fmt --fail --list launch.rego tests/launch_test.rego
opa check --strict launch.rego tests/launch_test.rego
opa test launch.rego tests/launch_test.rego
```
