# Launch a product for the first time

The project owner approves exact effects. The operator needs a
[registered target](manage-production-projects.md), matching
[rehearsal](rehearse-production-launch.md), a release record and reviewed
workflow. Check privacy, security, current capacity, cost, alert delivery,
tested recovery and numeric stop thresholds for error rate, latency, resource
use and mail failures. Set the observation duration and incident owner before
dispatch.

## Run a reviewed Terraform change

Use this procedure for each separately reviewed change, including withdrawal
and retirement. Every production asset must be managed by committed Terraform
through GitHub Actions and remote HCP Terraform. Prohibit local
applies, manual provisioning, direct AWS writes, imperative provisioners,
production image pushes and bucket sync. A missing workflow, registration or
trusted execution path blocks dispatch. For the public GptClaw foundation,
use its [dedicated workflow and private records](manage-production-projects.md)
instead of the product interface below.

1. Verify the repository and current `main` commit. Match the installed
   `.github/workflows/launch.yml` to the enrolled template, either
   `workflows/launch.yml` or `workflows/operator-launch.yml`. Check
   launch, inventory and release records using the
   [offline procedure](assess-production-readiness.md) as applicable.
2. Bind product, account, environment, HCP workspace, source and configuration
   revisions, candidate digests, precise effects and authorization. Review
   active operations first. The release operator uses
   `gptclaw-release-promotion` for product releases. Foundation operations
   belong exclusively to the authorized foundation operator.
3. Use the request ID from the reviewed `environments/<target>/release.json`.
   Dispatch each authorized mutation once. Record GitHub and HCP IDs, time,
   polling interval and deadline. The reviewed profile requires independent
   approval in `{target}-plan` and `{target}-apply` protected environments.
   For the sole-operator profile the registered owner manually dispatches
   plan and apply on the same current `main` commit, without GitHub
   environments or reruns. Both require review of the mandatory HCP policy
   outcome and the exact plan before apply.

| Operation | Input and required result |
|---|---|
| `plan` | Select `target` of `staging`, `production` or the dedicated `foundation`, and `request_id`. Obtain the HCP run identity. |
| `apply` | Use the same target and correlation, with `run_id` set to the exact reviewed HCP run. Require approval for this plan and effects. |
| `observe` | Query the same target and request with the HCP `run_id` when known. Omit it only for unique lookup of a lost receipt. Inspect sanitized status and verify the actual target separately. |

4. Before apply recheck target, commit, plan age, current authorization and
   asset ownership. In v1 do not apply a plan more than one hour old.
   Reject drift, unintended replacement, missing coverage,
   invalid scope or crossed project boundaries. A replan needs its own review.
   Never send raw plans, state or secrets to a client.
5. On timeout or lost receipt, look up the existing operation by repository,
   workflow, target, request and operation. Follow the uniquely correlated
   GitHub and HCP runs. The v1 observer makes at most 30 checks spaced
   ten seconds apart. For a product with a different reviewed observer,
   use its documented interval and deadline. Stop if the installed workflow
   and approved contract disagree. If ambiguous, stop with unknown outcome. Do not
   redispatch, bypass independent review or cancel another run.
   Reconcile inventory, release identity and behavior after a successful apply.

## First customer traffic

- Require fresh evidence of empty release history for the exact target,
  verified closed traffic, disabled delivery, checked data state and a
  rehearsed withdrawal path. Missing history is unknown. Use the
  [upgrade procedure](promote-production-release.md) for an existing release.
- Apply the reviewed candidate while traffic and sending remain closed.
  With the pilot database, bind the scheduled migration to its digest and
  slot. Check it finished before removing the schedule and starting services
  through a second reviewed change. Confirm the migration ledger, schema,
  deployed digests, readiness, certificate
  names, DNS ownership, expiry monitoring, prior DNS values and TTLs.
  Retain the initial baseline and exact candidate through subsequent steps.
- With explicit exposure scope, review and apply the route change. Keep
  delivery restricted to controlled recipients until authorized to release
  production mail. Ensure fixture queues and test overrides cannot escape.
  Verify user isolation and the approved external HTTPS journey, including
  durable writes and actual inbox observation where applicable.
- Watch numeric limits for the full observation window. On failure stop
  progression and follow [recovery](recover-production.md). On success
  hand over timestamps, actual digests, run IDs, probe and journey results,
  alerts, costs and unresolved items for owner acceptance. A successful
  apply alone leaves the product unverified.
