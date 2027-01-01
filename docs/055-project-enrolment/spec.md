# SPEC-055 · Ongoing deployment access and first production project

**Implementation in review · 21 December 2026 · Project owner** · [PRD-013](../platform/features.md#16-production-promotion) · [Design](technical-design.md) · [Tasks](tasks.md)

## When this milestone is done

Register a private application once. A push to `release/production` in that
repository starts GitHub Actions. Actions publishes the minimal Terraform
root from `enrolment/product/` to `product/` on `terraform/production`.
HCP Terraform Free follows that branch and automatically plans and applies
in the project's own workspace.
The project owner pushes once. There is no second confirmation, token
handling, run ID transfer or AWS or HCP sign-in for a routine deployment.

Prove this twice after removing setup access. A final plan must show no
drift. Dev must still work, and neither the product nor its credentials
may reach another project.

**First demonstration.** Create the production service's empty CloudWatch
log group with 30-day retention. Read it back, then apply one non-sensitive
revision tag in a later session. Retain it at the resource address the
service will use. No log messages, test servers or traffic are needed.
The project-specific decision and evidence belong in its private plan.

The [initial account](../054-production-launch/acceptance.md#initial-account-on-hcp-terraform-free)
has separate administrative and foundation state, an empty project list
and a monthly alert. Its AWS roles can manage only that budget. The
initial token was revoked. Reusing the create-only workflow would fail
its empty-state check. The larger [registry](../../templates/production/v1/foundation/README.md)
also assumes services and HCP permissions that were never installed.

## Branch decision

On 21 December 2026 ET, the project owner confirmed sole ownership of
the repository and chose to trust owner pushes on both product branches.
Push releases to `release/production`. Reserve
`terraform/production` for automation by convention. The project owner
accepts that a direct push to the generated branch can bypass Actions
and trigger an HCP apply within the project's scoped AWS permissions.
Revisit this decision before adding writers, integrations or permissions.

Keep existing protections. Neither branch requires a new ruleset, proof
that direct pushes are denied, a paid plan or a second reviewer.
Account administration retains separate confirmation of each change.

## Scope and decisions

- Keep the existing public GptClaw repository, private product repository,
  AWS account, HCP organisation and single operator. All provisioning,
  changes, repair and removal follow **committed Terraform → GitHub Actions
  → remote HCP Terraform → AWS**. The operator can review and apply their
  own plan. No new attestation is required.
- Enrol **production only**. Reserve capacity and names for future targets
  without creating staging. Prepare an empty immutable build registry,
  build identity, independent deployment roles, workspace and private
  registration. Leave candidate builds, service permissions, DNS changes,
  networks, public endpoints, databases, email and release to later work.
  The application release still has to meet its own rehearsal requirements.
- Manual setup belongs at registration and privilege changes only. Credential
  rotation is maintenance.
- This applies the selected GitHub integration only to the new product
  workspace. Account workspaces keep manual confirmation of the exact
  HCP run. Auto-apply is limited to the approved product configuration.
  A new service, permission, exposure or destructive operation needs its
  own reviewed scope.
- Implementation is authorised. Live enrolment, costs and acceptance
  remain separate. Previous temporary access has ended. Use a new
  authorised window for [registration](../../runbooks/register-production-project.md).
  After activation use the [push procedure](../../runbooks/deploy-enrolled-project.md).

## Account prerequisite

If the GitHub OIDC provider is absent, the project owner can separately
approve a single account addition under EN-01 and EN-02. Verify both
unchanged baselines first, then create only the GitHub provider for AWS STS
and verify an unchanged refresh of all 15 administrative addresses.
Retain it for every project. Reuse an existing compatible provider under its
current ownership. Neither route authorises a repository or creates a role.

## Requirements and evidence

| Requirement | Required behaviour | Acceptance criterion |
|---|---|---|
| EN-01 · Preserve the baseline | Reconcile the 14 administrative and two account resources with their existing state and verified identities. Keep prior access closed. | **EN-AC01** · Fresh plans for both existing workspaces have zero additions, changes, removals, replacements, imports and drift. Record operator evidence for the actual roles, budget, closed access and Dev baseline. |
| EN-02 · Control ongoing access | Separate account administration from routine deployments under the [branch decision](#branch-decision). Bind the owner, repository, revision, approved inputs, workspace, role and phase. Keep production credentials away from Dev, public records and unrelated jobs. | **EN-AC02** · Observe the expected AWS principals in plan and apply. Trace an owner push to `release/production` through Actions to one automatic HCP apply for the exact generated `terraform/production` commit. Before activation verify the trusted sender, workspace, run ID, terminal result and failure reporting. The publisher refuses an unrelated workflow, wrong ref or changed source. Account actions refuse expired access, a changed control revision or mismatched archive, workspace, phase or run. Private-project jobs never receive organisation-wide authority. Verify closure after success and interruption. |
| EN-03 · Enrol one project | Reserve the production identifier, repository, network range, unique DNS label, quota and cost allocation. Allow selection of the parent zone to wait until the project needs DNS. Establish separate build and deployment access and private state. | **EN-AC03** · Reconcile every approved address against live IDs and run receipts. Verify the private repository's identity, registry, access, bindings and disabled application launch path. A second synthetic project adds only its own allocations. Reject collisions, partial zone records, retired IDs and excess capacity. Deferring DNS leaves the generated Terraform and product registration unchanged. |
| EN-04 · Exercise the path twice | Use the same reviewed mechanism for first creation and the later in-place change. No repeat AWS bootstrap or owner token in a product. | **EN-AC04** · Record closed setup access, first successful deployment, second run changing only the tag, unchanged resource identity, and clean follow-up plans for all three states. No candidate or synthetic rehearsal evidence may be passed off as a release. |
| EN-05 · Contain failure | Preserve isolation, data and Dev availability. Recover an interrupted confirmation without duplicating it. | **EN-AC05** · Show actual denied access with safe read-only checks, negative policy tests for unsafe writes, an unchanged Dev marker before and after, and one recovered missing receipt. Reconcile state, permissions and residual cost after a stopped operation. |

## Handover

Deliver the reviewed code, operator runbook, private product registration and
a sanitised acceptance record mapped to the five criteria. Report deployed
and pending work separately. The project owner accepts this milestone when
the evidence passes. A successful first plan alone cannot establish ongoing
access. Keep [SPEC-054](../054-production-launch/tasks.md) open for remaining
budget delivery, multi-project trials and application launch evidence.
