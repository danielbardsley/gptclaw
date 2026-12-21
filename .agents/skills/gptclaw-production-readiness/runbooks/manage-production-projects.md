# Register or retire a project in a shared AWS account

The foundation operator owns account trust, shared parent zones, registry,
allocations, protected environments, workspace access and phase roles.
The product operator owns only the assigned project environment. Require a
reviewed [launch plan](assess-production-readiness.md), authorized account,
named owners, regional limits, budget and a bounded observation window.

## Registration

1. Confirm a separate, authorized foundation repository, protected management
   workflow, HCP workspace and trust anchor already exist. Stop if bootstrap
   is unresolved. No local setup, console provisioning or host-role reuse.
2. Capture approved baseline observations of running neighbors through their
   owners. Include digest, health, data marker, policy boundaries and cost
   tags. Do not read another project's state, secrets or records.
3. In the management repository, review `environments/foundation/config.json`
   containing the registry and the matching `release.json`. The registration
   PR must reserve an immutable project ID, repository,
   environment, region, domain delegation, sender identities, CIDRs, quotas,
   overlap capacity and budget. Include addresses, VPCs, load balancers,
   certificates, compute, RDS and regional sending headroom. Reject reuse,
   overlapping allocations or insufficient headroom before mutation.
4. Serialize reservations in the foundation workspace. Follow the
   [workflow procedure](launch-production.md) with target `foundation` in
   the authorized management repository only. Recheck reservations before
   applying the reviewed run. Verify isolated staging and production
   workspaces, phase roles, protected environments, bounded role passing,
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
separate foundation PR and protected apply. Preserve historical project IDs
and creation evidence. Verify neighbor baselines again. On any mismatch or
timeout halt further changes, reconcile the exact runs and use
[recovery](recover-production.md). Hand over both sets of run IDs, observed
isolation, retained assets, recurring costs, next review and owner.
