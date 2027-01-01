# Design 055 · Ongoing deployment access

**Implementation in review · 21 December 2026 · Project owner** · [Specification](spec.md) · [Tasks](tasks.md)

## Two ways to initiate a run

| Operation | Entry point | Result |
|---|---|---|
| Register or amend access | One guided registration in GptClaw. The owner consents to integrations, supplies temporary access once and reviews the account plans. | GitHub Actions submits complete configuration archives and confirms the exact HCP runs. Only private input fingerprints and opaque request IDs go in public Git. |
| Deploy within existing permissions | An owner push to the private product's `release/production`. | Actions publishes to `terraform/production`. HCP follows that single branch and applies the corresponding plan. No HCP API credential in routine jobs. |

This is a new product profile. Leave the [other profiles](../../templates/production/v1/sole-operator.md)
and the two live account workspaces on their existing confirmation rules.
The [VCS workflow](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/run/ui)
does not use the API archive, manual run-ID input or mandatory policy result
expected by [release.py](../../templates/production/v1/release.py). Never
pretend those checks passed or fall back to a weaker path after a denial.

## Keep the account intact

Start from the [deployed initial roots](../../templates/production/v1/initial/README.md)
at [54b9a30](https://github.com/danielbardsley/gptclaw/commit/54b9a308f2ac9f949c6ee023dc5340f583d15c84).
Keep the same organisation, state IDs, working directories, locks and
deletion protections. The administrative root requires the exact scoped
operator identity and the HCP provider to refresh. The foundation uses
its own dynamic AWS roles. Reconstruct inputs privately from approved
inventory, compare with HCP, and refuse guessed or inherited values.
Confirm the initial switch and secrets remain absent. Never replay the
[create-only request](../../templates/production/v1/administration.py).

| State | Transition and ownership |
|---|---|
| Administrative · `bootstrap/` | Preserve all 14 addresses, including the three managed policies, two roles, attachments and foundation HCP settings. Extend in place with keyed project trust, ceilings, HCP project, workspace, dynamic bindings and private repository configuration. Only the independent administrator may change permissions. |
| Foundation · `foundation/` | Keep `aws_budgets_budget.limit["account"]`, amount, recipient, 80% threshold and tags unchanged. Change `terraform_data.admission.input` in place from the empty list to sorted active keys. Add `aws_ecr_repository.build["<id>"]` once, immutable, encrypted, scan on push and protected against deletion. |
| Product · `product/` | One new state, initially empty, for `<id>-production` in HCP project `launch-<id>`. Keep a built-in enrolment marker and create only the service log group in AWS at the product's existing address. Later code must keep that address and tags, or demonstrate a no-replacement move in the same state. |

Add a continuation profile to [the kit](../../templates/production/v1/README.md)
that packages **complete** desired roots, including retained declarations.
Never point live state at the [full bootstrap](../../templates/production/v1/bootstrap/README.md)
or [full foundation](../../templates/production/v1/foundation/registry.tf) as-is.
They assume different policy ownership, scoped teams, policy sets and
additional services. [Free has neither teams nor policy sets](https://developer.hashicorp.com/terraform/cloud-docs/overview#technical-limits). No state download, copy, re-import, targeted apply or
cross-workspace state reading. Refuse any migration that proposes replacing
existing resources. First run both roots without new entries. Require
refresh and a real finished no-change plan, including the provider's no-op
terminal case. A successful job, skipped plan or unchanged count is insufficient.
Check the budget amount and destination privately. Do not spend money
or lower the threshold to force a notification. Receipt remains pending
under T05f until observed, independently of the enrolment demonstration.

Check the [current state version](https://developer.hashicorp.com/terraform/cloud-docs/api-docs/state-versions#fetch-the-current-state-version-for-a-workspace)
of the workspace independently of the original state lookup by ID.
Require agreement with the workspace relationship, expected state ID and
producing run. Reject intermediate snapshots. If HCP omits the
`intermediate` field, the workspace endpoint still identifies the current
Terraform input. The state must be finalized, processed, on 1.16.5 and have
the expected managed instance count. Read only metadata. Never follow
state download links.

## Missing GitHub issuer

Only the first, empty inventory can select `github-issuer`. Use the normal
registration dispatch, both no-change receipts, the existing account lock
and a separate scoped session. The plan must retain the 14 bootstrap
addresses and add exactly `aws_iam_openid_connect_provider.github[0]`
for `https://token.actions.githubusercontent.com` with only
`sts.amazonaws.com`. Omit a pinned certificate thumbprint as described
by the [pinned provider](https://github.com/hashicorp/terraform-provider-aws/blob/v6.68.0/website/docs/r/iam_openid_connect_provider.html.markdown).
Creation requires the full HTTPS URL. For subsequent unchanged plans,
[IAM readback](https://docs.aws.amazon.com/IAM/latest/APIReference/API_GetOpenIDConnectProvider.html)
can return the host alone. Verify the exact account provider ARN and
audience in either form. Check for roles that already reference the absent
provider before creation.
The phase cannot authorise a project or modify an existing issuer.

On independent readback and acceptance, the private inventory advances
to generation one with `github_issuer` set to `managed`. Refresh the 15
addresses, close access, and count that additional resource in HCP usage.
All subsequent bootstrap archives retain the deletion-protected address.
Inventories without the field keep the existing provider lookup and their
original fingerprints. Never toggle ownership to repair an interrupted run.

## Register once

The project owner supplies one private registration and starts the
administrative workflow from current GptClaw `main`. The [registration guide](../../runbooks/register-production-project.md)
pairs [one private setup file](../../templates/production/v1/examples/enrolment-setup.json)
with an accepted inventory and a [cost estimate](costs.md).
The helper validates inputs, captures state identities and carries
receipts between steps. Keep account-wide changes
under explicit plan review. The owner supplies the registration, consents
to the Apps, approves temporary access and reviews the plans. Automate
fingerprinting, transfer to protected inputs, preflight, confirmation of
the selected runs and cleanup verification. No transfer of private request JSON or run IDs by hand. A client helper must never apply Terraform or mutate AWS.
A new project repeats this process with a new key. Do not clone the foundation or rerun a neighbour's pipeline.

1. Validate the closed, versioned record before issuing temporary access.
   Include immutable project, repository and owner IDs, verified visibility,
   environment, account, region, workspace binding, reserved name, CIDR,
   unique DNS label, expected peak, cost allocation and responsible operator.
   Set the inventory's `parent_zone` and `zone_id` together to a verified
   pair or two explicit JSON nulls. Reserve each project's `domain` label
   in either case. These fields stay private and never enter the Terraform
   package or publisher export. Before provisioning DNS, verify ownership
   and all resulting names. Binding a deferred zone requires a separately
   reviewed inventory transition that preserves earlier reservations.
   Keep the version 1 CIDR and peak reservations private too. They do
   not select a network or allocate AWS services. A future shared network
   needs a versioned transition from the accepted inventory. Preserve
   the project identity, workspace, state and retained addresses. Leave
   service roots and service permissions outside the enrolment publisher.
   Record approved build subject, retention and any region-wide metadata
   read. Check existing projects, retired names, Dev ranges, reserved
   rehearsal space, concurrent capacity, current AWS quotas and HCP usage.
   Keep the complete registry private and durable across windows. Compare
   its revision with the last accepted inventory under a single account
   lock. Reject omissions, reuse, overlap and stale writes. Export only
   the selected project's non-secret registration and digest.
2. For registration, obtain separate authorisation for a bounded access
   window. [Connecting HCP's GitHub App](https://developer.hashicorp.com/terraform/cloud-docs/users-teams-organizations/api-tokens#github-app-backed-vcs-and-api-token-types)
   requires GitHub OAuth consent and a **user** API token. The previous
   owners team token cannot do this. Check all organisations reachable by
   the user token, including Dev access. Keep it only as a temporary
   sensitive provider input in the administrative workspace. Use a fresh
   expiring team credential for dispatch only in a main-only GptClaw
   environment. No product receives either. Record owner, reason, scope,
   UTC expiry and removal steps. Request a fresh non-root AWS session
   scoped to the named administrative changes. Check issuer
   ownership and audiences first. Reuse existing issuers unchanged. If the
   GitHub issuer is missing, require a reviewed Terraform addition through
   this same path. Never borrow Dev credentials. Inventory effective
   permissions, session duration and scope size before starting. Split
   oversized changes into separately scoped plans, never wildcard IAM.
3. The administrative root adds only the approved repository's ECR rights
   to the foundation policies and ceiling. Review the exact policy diff
   independently. Retain the budget grant. Plan may inspect only, apply
   may create, tag and configure only `build/<id>`. Neither gets IAM,
   state administration, deletion or image publishing rights. Use
   [registry conventions](../../templates/production/v1/foundation/registry.tf)
   for allocation and repository creation. Record the new slot as pending
   until all checks pass. Never activate a partially bound project.
4. Bind private repository variables through administrative Terraform
   using a time-limited installation credential per repository. Use static
   provider aliases for each registered repository, with read-only access
   to existing bindings during refresh and write only on the selected one.
   Prove a full refresh with two repositories. Never use a wildcard token.
   Verify the target's identity, Actions writers and
   installed apps again. Supply the registry URL, build role, region,
   owner and repository IDs, exact workspace and registration fingerprint.
   Provision each binding only after its producer succeeds. Keep secrets
   out of Terraform state and ordinary inputs. A missing safe credential
   delivery mechanism blocks activation. Complete the branch proof below.
   Revoke at the issuer and remove temporary copies on completion, expiry
   or interruption. Record times **before** exercising product deployment.

On account plan and apply compare the reviewed commit, private digest,
workspace ID, uploaded archive, expected actions and HCP run ID. Require
a non-empty ID for apply **before** inspecting locks. Accept a lock only
when its owner is that same current run. Treat an unknown response as
observe-only. Report directory, version, destroy and sharing errors by field.
The [initial adapter](../../templates/production/v1/administration.py) and
[release adapter](../../templates/production/v1/release.py) need separate
tests for these cases.

## Permanent AWS access

Use separate [HCP phase roles](https://developer.hashicorp.com/terraform/cloud-docs/dynamic-provider-credentials/aws-configuration)
with `TFC_AWS_PROVIDER_AUTH=true`, `TFC_AWS_PLAN_ROLE_ARN` and
`TFC_AWS_APPLY_ROLE_ARN`. Trust only the approved issuer, audience,
organisation, project, workspace and exact `run_phase`. Pin account and
region. Reject inherited credentials, fallback roles, state consumers
and unrelated run triggers. Neither deployment role receives IAM mutation, role passing, secret
reads, log content access or account administration.

| Identity | Initial capability |
|---|---|
| `build-<id>` | Verified private GitHub OIDC subject on main, audience `sts.amazonaws.com`. Only image publication and scan lookup for this repository, with the documented [ECR login exception](https://docs.aws.amazon.com/AmazonECR/latest/userguide/image-push-iam.html). No infrastructure changes. Prove identity and harmless access without publishing an image. |
| `deploy-<id>-production-plan` | Read group metadata and its tags. [DescribeLogGroups](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazoncloudwatchlogs.html) can disclose regional names. Require explicit review and constrain region. Do not enable regional ECS task definition reads. |
| `deploy-<id>-production-apply` | The same reads plus creation, retention and approved tag operations on the exact `/ecs/<id>-production` group. Keep a separately managed boundary. No delete, stream, event or sibling write. |

Verify actual provider calls against the pinned versions, including tag
handling. Stop on an unexpected permission requirement and return a
specific reviewed change. Do not attach the full service policy early.

## Prove the push path before enabling AWS writes

1. The [caller](../../templates/production/v1/workflows/enrolment-deploy.yml)
   listens on `release/production`. Its [pinned workflow](../../.github/workflows/enrolment-publish.yml)
   publishes to `terraform/production` with a dedicated App. The built-in
   token has read-only repository access. Install the publisher for that
   one repository with only contents write and metadata read access.
   Follow the [owner's branch decision](spec.md#branch-decision).
   Preserve existing protections without installing rules or testing
   direct-push denial. A direct push to `terraform/production` can bypass
   Actions and trigger HCP within the scoped AWS grants. Review both tips
   and integrations on registration and suspend publication on unexpected writes.
2. Use one publisher identity per project. Guide the owner through
   external App consent once. Use a Terraform-managed Secrets Manager
   version with [write-only input](https://github.com/hashicorp/terraform-provider-aws/blob/v6.68.0/website/docs/r/secretsmanager_secret_version.html.markdown)
   and an ephemeral variable for its signing key. Prove subsequent plans
   can refresh without the key. Never put it in GitHub, state, a plan or
   the registered application. An isolated publisher job may read only
   that secret using GitHub OIDC. Match audience, verified subject, owner,
   actor and repository IDs, source release ref and a pinned reusable workflow
   [job_workflow_ref](https://docs.aws.amazon.com/IAM/latest/UserGuide/reference_policies_iam-condition-keys.html).
   Check the caller workflow and event there. Execute no product scripts
   in this job. Mint a short-lived installation token for one repository,
   revoke after publication and provide rotation and suspension procedures.
   Treat app-key exposure as repository write compromise.
3. With **no product AWS mutation permission**, use the publisher to
   create a branch containing only a built-in `terraform_data.enrolment`
   record. Retain that address and registration digest in product state,
   including during the later service rollout. Verify a push to the source
   branch produces one minimal generated commit. Check unrelated workflows,
   stale inputs, other refs and failed publication on synthetic fixtures.
4. Bind the private workspace using the [pinned TFE provider](https://github.com/hashicorp/terraform-provider-tfe/blob/v0.84.0/website/docs/r/workspace.html.markdown)
   to the exact repository, `terraform/production` and `product/`. Disable tag,
   pull request speculative, sibling, destroy and run-trigger paths. Use
   GitHub Actions during registration to initialise the inert configuration
   through the [HCP runs API](https://developer.hashicorp.com/terraform/cloud-docs/api-docs/run)
   against the verified VCS revision. Change the marker from provisional
   to registered through Actions. Prove that the App's push triggers exactly
   one HCP run reaching `applied`. A no-op cannot prove auto-apply.
   If initialisation needs a direct console run, stop before granting write access. No manual deployment fallback.
5. Prove automatic feedback before enabling product writes. Test the
   [native VCS status events](https://developer.hashicorp.com/terraform/cloud-docs/users-teams-organizations/organizations/vcs-status-checks)
   on the generated `terraform/production` commit. Match a trusted HCP
   sender, exact workspace, generated SHA, run ID and terminal apply result.
   Exercise success, a controlled failure, replay and missing completion.
   A plan status, generic green check or email alone cannot clear the
   deployment lock.
   This capability is unverified. If native checks do not carry that
   evidence, stop at feasibility and propose a separately reviewed
   authenticated HCP completion notification receiver. Do not add a public
   callback, change account-wide settings or store a standing HCP owner token.
6. Only then authorise the bounded product apply policy, check the final
   bindings and retire setup access. Keep both branch tips unchanged
   through activation. Disable the legacy product dispatch path for this
   target. Do not enable automatic apply on the administrative workspaces.

## Routine deployment and recovery

- Serialise by immutable project and target. Verify the private original
  repository and owner, first attempt, reviewed workflow, current source SHA,
  registered target, expected previous tip and last accepted inventory.
  Export the minimal Terraform source to `enrolment/product/` on
  `release/production`. The publisher reads Terraform only from that
  directory at the source SHA. Leave any existing application `product/`
  tree untouched. On `terraform/production` publish only `product/`, the
  HCP working directory, in one fast-forward commit. Include the verified
  root, its lock when required, generated inputs and request metadata.
  Exclude app code, workflows, credentials, overrides,
  symlinks, provisioners, alternate providers and arbitrary refs. Recheck
  the live source and previous tip at publication. Do not publish over an
  unresolved run.
- Bind the source SHA, request ID and digest to the release commit. Check
  [HCP VCS metadata](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/run/run-environment),
  workspace, AWS identity and approved values in Terraform. Enforce a fixed
  resource name, retention, tags and `prevent_destroy`. Auto-apply removes
  manual inspection of the remote plan. Constrain the actual AWS effects by
  policy and use preconditions to refuse unexpected inventory. This proposal
  covers only the narrow enrolment root. Never point it at the full service.
- Use a separate GitHub OIDC read-only check of the approved AWS metadata
  and revision tag. Deliver HCP [completion and error notifications](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/settings/notifications)
  to the owner automatically. Record the source, release commit, Actions and
  HCP IDs, observed role sessions and result in private evidence. Distinguish
  publication, AWS readback and HCP completion. A green PR check proves no
  apply. If status is ambiguous, report pending and block new publication.
  Prove reliable correlation without an owners token before accepting this
  profile. A repeat verification commit may change only request metadata
  excluded from desired state. Confirm a real refresh, not a skipped webhook.
- On failure freeze publication, reconcile the exact run and inventory, and
  retain state and the prior release. Do not replay an uncertain write or
  force-unlock. Restore the previous allowed tag with a new reviewed
  forward commit. For compromised access suspend the publisher, revoke
  credentials and use the independent administrative path to withdraw
  the affected grants. Recover partial registration from the observed
  inventory with a corrective plan. Never delete the log group, registry,
  shared issuer or workspace as automatic rollback.

The [deployment runbook](../../runbooks/deploy-enrolled-project.md)
covers owner pushes, revision recovery and suspension.
[Tasks and verification matrix](tasks.md) map the tests, dependencies and
required evidence to EN-01–05.
