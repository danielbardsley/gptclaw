# Recover a failed or uncertain release

The responder gathers the last verified release, target, operation identity,
observed symptom, affected data, stop limits, recovery time and allowable
loss. Use only authorized sanitized evidence. The recovery owner confirms
scope for withdrawal, corrective changes and any data loss. If authority
is missing, prepare the exact action and alert the owner through the approved
incident process. Keep unrelated projects running.

## Identify and contain

1. Halt further promotion. Reconcile an uncertain operation by request,
   GitHub and HCP run IDs within the documented polling deadline. Recheck
   deployed digests, current routes, schema and migration ledger, active
   workers and sending mode. A timeout or missing receipt is unknown.
   Do not submit another mutation or cancel an unrelated run.
2. Follow the [workflow procedure](launch-production.md) for all changes.
   If a candidate failed before switching, confirm the previous route still
   serves users. Otherwise, within scope withdraw affected traffic at the
   listener or edge, stop affected senders and consumers, and quarantine
   unsent work. Check access with stale DNS and cached clients. Preserve
   writes, delivery keys and suppressions. Delivered mail cannot be recalled.

## Choose one reviewed recovery path

| Actual state | Next step |
|---|---|
| First launch | Keep the route closed and sending disabled. Retain the database, backups and any writes. Prove withdrawal externally. Prepare a corrected candidate and a new review. |
| Prior artifact remains compatible | Confirm digest, client and schema compatibility. Restore the matching source tree and original manifest in a reviewed change. Recheck the [build evidence](rehearse-production-launch.md) for the enrolled profile. Restore selection and worker ownership via Terraform. Verify only one active consumer group. |
| Incompatible or partial migration | Keep writes controlled. Reconcile the exact locked job and ledger before any new work. Prefer a rehearsed forward correction. Never reset or blindly downgrade the database. |
| Restore required | Verify backup identity, source, schema and recovery point. Use Terraform to restore a separate isolated target. Retain the source. Verify integrity, known rows, scoped reads and writes. Measure recovery time and loss against limits. Reconcile intervening writes and obtain explicit authorization for any loss before switching. |

Confirm the recovered state through observed identity, route, data integrity,
alerts and appropriate user checks. Reopen traffic, resume workers and release
quarantined mail only within scope and after duplicate checks. A submitted
job, source revert or successful infrastructure apply cannot prove recovery.

At the observation deadline record recovered, failed or unknown, with actual
timestamps, versions, retained assets, recovery and original run IDs, remaining
risk and next action owner. Exclude logs, message content, addresses, tokens,
state and plans. Resume by observing outstanding runs before any retry.
