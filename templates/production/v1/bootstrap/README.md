# Prepare one account foundation

The account operator adopts this root in an **existing independently
authorized administrative Terraform pipeline**. It prepares the protected
workspace and workflow environments for the [account foundation](../foundation/README.md).
One foundation can enroll many separate product workspaces.

## Before the first plan

- Verify the creation records for the administrative GitHub Actions
  workflow, its protected main branch, remote HCP workspace and phase
  identities. Check its own exact-run approval and inventory controls.
  Preserve independent ownership of these identities, the HCP issuer and
  the existing policy grants. The Dev, foundation and product deployment
  roles cannot serve as the administrative path. If that path is absent,
  stop here and record the missing trust with the account operator.
- Select a separate management repository with a protected `main` branch,
  independent reviewers and GitHub environment protection support. Adopt
  the [management workflow](../workflows/launch.yml) and the foundation
  files using the [kit](../README.md). Verify owner, numeric repository
  ID, reviewer IDs and branch protections. Check for existing environment
  policies, broader repository secrets and conflicting names before
  allocating either gate.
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

## Two reviewed administrative runs

1. Pin this [Terraform root](versions.tf), its lockfile and the sibling
   [policy source](../foundation/launch.rego) at the same reviewed revision.
   The administrative configuration archive must contain both
   `bootstrap/` and `foundation/launch.rego` with working directory
   `bootstrap`. A later foundation release uploads its own configuration.
   Pass the selected [management inputs](management.tf) using the shape
   of the [synthetic test fixture](tests/management.json). Omit
   `sealed_phase_tokens`. Review the GitHub-initiated HCP plan, confirm
   its exact ID through the protected administrative workflow and observe
   the resulting inventory.
2. Confirm the [workspace and mandatory policy](workspace.tf), main-only
   [environment protections](gates.tf), distinct AWS role subjects and
   HCP team access. Confirm no state sharing, policy override, direct
   VCS execution, auto-apply or inherited team privilege. Verify the
   issuer can create expiring team credentials via the approved
   Terraform path. Seal each under the current public key for its own
   GitHub environment. In the protected administrative HCP input
   `sealed_phase_tokens` supply both `plan` and `apply`, each with
   `key_id` and `ciphertext`. Keep even ciphertext out of Git and reports.
   Review a second plan limited to the two `HCP_TOKEN` environment secrets.
   Approve and observe that run separately. A missing issuer, unknown
   gate or changed key blocks binding.

Use the [foundation workflow](../workflows/launch.yml) for a harmless
plan and a deliberately denied one. Check the mandatory policy result,
cross-phase denials, credential expiry and inventory, then confirm a
repeat no-change plan before [enrollment](../foundation/README.md#review-an-enrollment).
Record sanitized revisions, workflow and HCP run IDs, target identity,
denials and recovery owner. Mock plans leave these live checks open.

## Rotation and recovery

Preserve both bindings in subsequent administrative runs. Reissue and
reseal credentials through the same issuer and reviewed workflow.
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
