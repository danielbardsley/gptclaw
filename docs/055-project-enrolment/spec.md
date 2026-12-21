# SPEC-055 · Ongoing deployment access and first production project

**Draft · 21 December 2026 · Project owner** · [PRD-013](../platform/features.md#16-production-promotion) · [Design](technical-design.md) · [Tasks](tasks.md)

## When this milestone is done

Register a private application once. From then on the project owner selects
**Deploy** on the product's current `main`. GitHub Actions publishes a
reviewed revision to a dedicated release branch. HCP Terraform Free follows
that branch, plans and applies in the application's own workspace. The
owner receives the result without signing in to AWS or HCP, copying a run
ID, handling tokens or confirming a second time.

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

## Scope and decisions

- Keep the existing public GptClaw repository, private product repository,
  AWS account, HCP organisation and single operator. All provisioning,
  changes, repair and removal follow **committed Terraform → GitHub Actions
  → remote HCP Terraform → AWS**. The operator can review and apply their
  own plan. Preserve existing protections. Add a write restriction for the
  release branch only. No additional reviewer, status check or attestation.
- Enrol **production only**. Reserve capacity and names for future targets
  without creating staging. Prepare an empty immutable build registry,
  build identity, independent deployment roles, workspace and private
  registration. Leave candidate builds, service permissions, DNS changes,
  networks, public endpoints, databases, email and release to later work.
  The application release still has to meet its own rehearsal requirements.
- Manual setup belongs at registration and privilege changes only. Credential
  rotation is maintenance. A direct push, including one by the project
  owner, must be rejected before enabling product AWS writes. If the
  private repository lacks enforceable [branch rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets),
  report the GitHub Pro prerequisite. Do not upgrade or grant exceptions.
- This applies the selected GitHub integration only to the new product
  workspace. Account workspaces keep manual confirmation of the exact
  HCP run. Auto-apply is limited to the approved product configuration.
  A new service, permission, exposure or destructive operation needs its
  own reviewed scope.
- The owner selected HCP Free and a release branch written by Actions.
  Detailed permissions, costs and live changes remain proposals. Review
  of this draft, implementation, live changes and acceptance are separate.
  Earlier one-time access has ended. Never reactivate it for this work.

## Requirements and evidence

| Requirement | Required behaviour | Acceptance criterion |
|---|---|---|
| EN-01 · Preserve the baseline | Reconcile the 14 administrative and two account resources with their existing state and verified identities. Keep prior access closed. | **EN-AC01** · Fresh plans for both existing workspaces have zero additions, changes, removals, replacements, imports and drift. Record operator evidence for the actual roles, budget, closed access and Dev baseline. |
| EN-02 · Control ongoing access | Separate infrequent administration from repeat project use. Bind the owner, repository, revision, approved inputs, workspace, role and phase. Keep production credentials away from Dev, public records and unrelated jobs. | **EN-AC02** · Observe the expected AWS principals in plan and apply. Test direct pushes, an unrelated workflow and automatic success and failure reporting before activation. Wrong actor, ref, target, archive, run, phase, expired access or changed main at publication fails before a write. Private-project jobs never receive organisation-wide authority. Verify closure after success and interruption. |
| EN-03 · Enrol one project | Reserve the production identifier, repository, network range, DNS name, quota and cost allocation. Establish separate build and deployment access and private state. | **EN-AC03** · Reconcile every approved address against live IDs and run receipts. Verify the private repository's identity, registry, access, bindings and disabled application launch path. A second synthetic project adds only its own allocations. Reject collisions, retired IDs and excess capacity. |
| EN-04 · Exercise the path twice | Use the same reviewed mechanism for first creation and the later in-place change. No repeat AWS bootstrap or owner token in a product. | **EN-AC04** · Record closed setup access, first successful deployment, second run changing only the tag, unchanged resource identity, and clean follow-up plans for all three states. No candidate or synthetic rehearsal evidence may be passed off as a release. |
| EN-05 · Contain failure | Preserve isolation, data and Dev availability. Recover an interrupted confirmation without duplicating it. | **EN-AC05** · Show actual denied access with safe read-only checks, negative policy tests for unsafe writes, an unchanged Dev marker before and after, and one recovered missing receipt. Reconcile state, permissions and residual cost after a stopped operation. |

## Handover

Deliver the reviewed code, operator runbook, private product registration and
a sanitised acceptance record mapped to the five criteria. Report deployed
and pending work separately. The project owner accepts this milestone when
the evidence passes. A successful first plan alone cannot establish ongoing
access. Keep [SPEC-054](../054-production-launch/tasks.md) open for remaining
budget delivery, multi-project trials and application launch evidence.
