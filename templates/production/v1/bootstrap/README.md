# Prepare one account foundation

For a new account foundation on HCP Terraform Free, follow the
[initial setup](../initial/README.md). The procedure below requires an
independent administrative path and support for scoped teams and policies.

The account operator adopts this root in an **existing independently
authorized administrative Terraform pipeline**. It prepares the workspace
and GitHub bindings for the [account foundation](../foundation/README.md).
One foundation can enroll many separate product workspaces. The project
owner may operate both paths using separate identities and state.

For public GptClaw, the [optional bootstrap workflow](administration.md)
uses a separately authorized administrative HCP workspace. It starts
disabled. Use it to establish foundation trust, bind the two phase tokens
and attach the private record for each foundation request. Use
[`foundation.yml`](../../../../.github/workflows/foundation.yml) for the
subsequent account changes. Both workflows require committed Terraform
and remote HCP execution initiated by GitHub Actions.

## Before the first plan

- Verify the creation records for the administrative GitHub Actions
  workflow, its existing protections, remote HCP workspace and phase
  identities. Check its own exact-run approval and inventory controls.
  Preserve independent ownership of these identities, the HCP issuer and
  the existing policy grants. The Dev, foundation and product deployment
  roles cannot serve as the administrative path. If that path is absent,
  stop here and record the missing trust with the account operator.
- For [public GptClaw](../sole-operator.md#manage-the-foundation-from-public-gptclaw),
  set `management.public_foundation = true` only for `gptclaw` repository
  ID `1358399482` with both `operator_id` and `github_owner_id` set to
  `8332832`. Use an empty `reviewers` array in the bootstrap target.
  Inspect the [foundation workflow](../../../../.github/workflows/foundation.yml)
  on `main`, all writers and installed apps. No new repository is needed.
  Keep development and product credentials separate from the foundation.
- For an existing private management repository with a sole operator, leave
  `public_foundation` off, set `management.operator_id` equal to
  `management.github_owner_id` and omit `reviewers`. Verify the numeric
  IDs, writers and [owner workflow](../workflows/operator-launch.yml).
  Both sole-operator options use repository variables and secrets without
  GitHub environments.
- For the reviewed profile omit `operator_id`. Require protected `main`,
  independent reviewers and GitHub environment protection support. Adopt
  the [reviewed workflow](../workflows/launch.yml) from the [kit](../README.md).
  Verify owner, repository ID, reviewer IDs and branch protections. In both
  profiles check for conflicting names, policies and broader credentials.
- Verify an HCP organization with mandatory OPA support, remote execution,
  an authorized credential issuer and available names for the policy
  `gptclaw-foundation-v1`, the project and workspace
  `gptclaw-foundation-<account-id>` and their phase teams. Verify the
  existing AWS issuer for `app.terraform.io` with the
  `aws.workload.identity` audience. Use `hcp_oidc_exists = true` in the
  subsequent foundation registry. Keep existing issuer ownership intact.
- Review the effective permissions behind each selected customer-managed
  policy and the boundary against the foundation inventory. Restrict
  planning to the required reads. Scope writes, delegation and role
  passing to approved registry resources. Exclude changes to the issuer,
  administrative or foundation roles, their attachments, boundaries and
  policies, and the Dev resources. Confirm denial independently. ARN
  validation alone cannot establish the contents of a policy.
- Prepare scoped provider authorization for GitHub, HCP and AWS within
  the administrative workspace. Arrange separate GitHub and HCP provider
  authorization for the new foundation workspace through the existing
  protected issuer. Restrict its access to enrolled products. Keep
  administrative grants, credentials and state out of the new workspace.

## Establish trust and bind credentials

1. Pin this [Terraform root](versions.tf), its lockfile and the sibling
   [policy source](../foundation/launch.rego) at the same reviewed revision.
   The administrative configuration archive must contain both
   `bootstrap/` and `foundation/launch.rego` with working directory
   `bootstrap`. A later foundation release uploads its own configuration.
   Pass the selected [management inputs](management.tf) using the shape
   of the [synthetic test fixture](tests/management.json). Omit
   `sealed_phase_tokens` and `sealed_foundation_records`. Review the
   GitHub-initiated HCP plan, confirm its exact ID through the
   administrative workflow and observe the resulting inventory.
2. Confirm the [workspace and mandatory policy](workspace.tf), selected
   [GitHub bindings](gates.tf), distinct AWS role subjects and
   HCP team access. Confirm no state sharing, policy override, direct
   VCS execution, auto-apply or inherited team privilege. Verify the
   issuer can create expiring team credentials via the approved
   Terraform path. Seal each under the current repository Actions public
   key for a sole operator or its own environment key in the reviewed
   profile. In the protected administrative HCP input
   `sealed_phase_tokens` supply both `plan` and `apply`, each with
   `key_id` and `ciphertext`. Keep even ciphertext out of Git and reports.
   Review a second plan limited to `FOUNDATION_PLAN_HCP_TOKEN` and
   `FOUNDATION_APPLY_HCP_TOKEN` repository secrets for a sole operator
   or the two `HCP_TOKEN` environment secrets for independent reviewers.
   Approve and observe that run separately. A missing issuer, unknown
   target or changed key blocks binding.

For public GptClaw verify `PUBLIC_FOUNDATION=true` and the pinned
`FOUNDATION_TARGET_SHA`. The individual account, region and HCP target
variables belong only in private management repositories. Before each new
request, follow the [private record procedure](../sole-operator.md#manage-the-foundation-from-public-gptclaw).
The approved issuer seals `release`, `config` and `workspace_id` together
under the current repository Actions public key. Bind `FOUNDATION_RECORDS` using
`sealed_foundation_records` with `key_id` and `ciphertext` in a separate
administrative Terraform run. Preserve both phase credentials. Finish or
reconcile the outstanding request before rotating its record.

During authorized verification, use the selected foundation workflow for
a harmless plan and a deliberately denied one. Check the mandatory policy result,
cross-phase denials, credential expiry and inventory, then confirm a
repeat no-change plan before [enrollment](../foundation/README.md#review-an-enrollment).
Record sanitized revisions, workflow and HCP run IDs, target identity,
denials and recovery owner. Mock plans leave these live checks open.

## Rotation and recovery

The optional bootstrap workflow handles initial trust, initial token
binding and record changes only. Use the existing separately authorized
administrative Terraform pipeline for revocation, token rotation, corrective
changes and retirement. Preserve both bindings in subsequent runs unless
their removal is authorized. Reissue and reseal credentials through the
same issuer and reviewed workflow.
Verify replacements before revoking old grants. If access is suspect,
suspend dispatch, revoke affected credentials through the authorized path
and review an explicit empty binding map to remove the GitHub secrets.
Reconcile outstanding GitHub and HCP run IDs before retrying. Restore
the last compatible reviewed configuration through a new protected plan.
Retain workspace state, trust and policy protections. Any retirement
needs separate review of dependent projects, resources and retention.

## Offline verification

From this directory run the pinned Terraform commands below. The
[tests](tests/bootstrap.tftest.hcl) use mocked providers and plan only.

```sh
terraform fmt -check -recursive
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
terraform test
```
