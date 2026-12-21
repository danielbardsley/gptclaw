# Register or retire a project in a shared AWS account

The foundation operator owns account trust, shared parent zones, registry,
allocations, GitHub bindings, workspace access and phase roles.
The product operator owns only the assigned project environment. Require a
reviewed [launch plan](assess-production-readiness.md), authorized account,
named owners, regional limits, budget and a bounded observation window.

## Check the enrollment profile

Select management and each product independently. Both use committed
Terraform through GitHub Actions and remote HCP Terraform, including bootstrap.

- **Sole operator** applies to private personal repositories for management
  or containers. Pin the numeric repository ID and set `operator_id` to the
  owner's numeric ID. Omit reviewers and required checks. Verify each writer
  and installed app with workflow access is trusted with deployment secrets.
  If trust changes, suspend dispatch, rotate credentials and reconcile runs.
  Verify the workspace and teams before binding separate sealed plan and
  apply credentials as repository secrets for each target through Terraform.
- **Reviewed** retains protected branches, required checks, GitHub environments
  and independent approval. Use this profile for teams and static sites.
  Changing an existing enrollment requires a reviewed migration.

### Public GptClaw foundation only

With explicit `management.public_foundation = true`, the original GptClaw
repository may manage the foundation. Verify pinned numeric repository and
owner IDs. The owner manually dispatches `.github/workflows/foundation.yml`
on current `main`. Use opaque request IDs. Review configuration and release
records and workspace ID privately. Commit only the opaque request ID and
the combined SHA-256 fingerprint.
The issuer encrypts the records for the repository. Administrative Terraform
through GitHub Actions binds the `FOUNDATION_RECORDS` secret. Reconcile any
fingerprint mismatch before proceeding. Keep all product repositories private.

## Registration

1. Confirm an authorized management workflow in GptClaw or the selected
   management repository, an HCP workspace and an existing trust anchor. Stop if bootstrap
   is unresolved. No local setup, console provisioning or host-role reuse.
2. Capture approved baseline observations of running neighbors through their
   owners. Include digest, health, data marker, policy boundaries and cost
   tags. Do not read another project's state, secrets or records.
3. Review the registry in `environments/foundation/config.json` and the
   matching `release.json` privately. For public GptClaw use the sealed
   records above. Reserve an immutable project ID, repository,
   environment, region, domain delegation, sender identities, CIDRs, quotas,
   overlap capacity and budget. Include addresses, VPCs, load balancers,
   certificates, compute, RDS and regional sending headroom. Reject reuse,
   overlapping allocations or insufficient headroom before mutation.
4. Serialize reservations in the foundation workspace. Use the public
   GptClaw procedure above or the private [workflow procedure](launch-production.md)
   with target `foundation`. Review the mandatory HCP policy and exact plan.
   Bind apply to the same commit, request and HCP run. Recheck reservations before
   applying the reviewed run. Verify isolated staging and production
   workspaces, phase roles, profile bindings, bounded role passing,
   delegated zones, independent networks and aggregate billing alarms.
   Release only approved non-secret outputs to the product.
5. Confirm scoped access through authorized isolation tests. A project role
   must be denied access to foundation changes, neighbor state, secrets,
   DNS and data. Names and tags alone are insufficient. Check regional
   sender caps and stop controls. Recheck neighbor baselines and confirm
   a repeat plan has no unintended changes. Continue to
   [staging](rehearse-production-launch.md) only within the approved scope.

## Retirement

Confirm explicit removal scope, dependency owners, data retention, backup
restore evidence and costs. Use project-only reviewed Terraform changes to
withdraw routes, disable sends and jobs, and preserve protected data and
backups. Inspect remaining references and a removal plan. Stop on any shared,
foreign or protected asset, uncertain ownership or unapproved loss. Execute
only approved removals through the project workflow. Retain the state and
access needed to manage retained assets.

After dependency checks, release unused grants and delegations through a
separate foundation PR and reviewed apply. Preserve historical project IDs
and creation evidence. Verify neighbor baselines again. On any mismatch or
timeout halt further changes, reconcile the exact runs and use
[recovery](recover-production.md). Hand over both sets of run IDs, observed
isolation, retained assets, recurring costs, next review and owner.
