# SPEC-053 technical design — Start the retained Android runner

**Live verification pending · OPS-005 · 2026-12-18 · Owner — project owner**

[Specification](spec.md) · [Tasks](tasks.md) ·
[Host pipeline contract](../001-bootstrap-remote-development-host/spec.md) ·
[Runner contract](../051-android-emulator-runner/spec.md)

## Observed pipeline

Reviewed [main at f8bc607](https://github.com/danielbardsley/gptclaw/commit/f8bc607cf0702e62e11fca1eeaffa18793b5bd9c)
and successful GitHub Actions jobs. Both [development](../../.github/workflows/terraform-dev-host.yml)
and [federation](../../.github/workflows/terraform-tailscale-federation.yml)
use `needs: quality` for plan and apply. Each dispatch runs the serial
[repository checker](../../scripts/check-repository.sh) and Terraform checks.
The development concurrency group covers the entire workflow, including PRs.
A second workflow sharing that group would still queue behind unrelated tests.

| Historical dispatch | Repository checker | Entire quality job | Protected remote job |
|---|---:|---:|---:|
| [Start, rotation off, Dec 15](https://github.com/danielbardsley/gptclaw/actions/runs/49665274105) | 43m 06s | 43m 37s | Apply 2m 41s |
| [Key staging plan](https://github.com/danielbardsley/gptclaw/actions/runs/49133856814) | 18m 18s | 18m 45s | Plan 1m 15s |
| [Matching staging apply](https://github.com/danielbardsley/gptclaw/actions/runs/49605835269) | 24m 11s | 24m 38s | Apply 2m 29s |

Approximate times from job log timestamps, with the checker measured to
the next step. Columns overlap. Queues, approval gaps and device boot are
excluded. The [staging pair](../051-android-emulator-runner/tasks.md) illustrates
repeated checks on one SHA. Key changes stay on the tested path. No timing
here measures the proposed workflow.

The ordinary start applied 0 additions, 16 updates and 0 destructions.
Fifteen updates included `DeploymentRevision`. The workflow passes the
dispatch SHA to [provider tags](../../infra/dev-host/locals.tf) on every
deployment. Today's apply job runs `terraform apply -auto-approve`, which
[creates a new plan](https://developer.hashicorp.com/terraform/cli/commands/apply#automatic-plan-mode)
after the speculative review. Skipping quality based on `running`
would let unrelated changes through. Routine [resource targeting](https://developer.hashicorp.com/terraform/cli/commands/plan#resource-targeting)
includes dependencies and can hide drift.

## Routing and concurrency

1. A single manual dispatch of [.github/workflows/android-runner-start.yml](../../.github/workflows/android-runner-start.yml)
   runs one job. Require exact `gptclaw-dev-host` confirmation on current
   `main` for this specific start. Reject reruns, wrong refs and other events.
   The operator cannot supply a run ID, Terraform inputs or a target.
2. Keep both `needs: quality` dependencies in the ordinary development workflow.
   Add the new workflow to its pull-request and main-push path filters.
   Its existing `scripts/**` filter covers the new helper and tests.
   Keep deployment inputs out of mocked tests per [PR #126](https://github.com/danielbardsley/gptclaw/pull/126).
   Leave federation, including its separate environment and tests, untouched.
3. Move `terraform-gptclaw-dev-host` from workflow level to the three
   protected jobs (ordinary plan, ordinary apply and Android start). Keep
   `cancel-in-progress: false`. Use [GitHub's queued concurrency](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax#jobsjob_idconcurrency)
   with `queue: max` to prevent a later request displacing a pending one.
   Leave CI outside that group. Recheck freshness under the lock after
   approval. Keep the same lock through both start steps.
   Check HCP for unresolved operations even after a GitHub job ends.
4. Keep ordinary plan and apply fully tested even when their inputs happen
   to be `running` and `none`. The default `stopped` on an ordinary apply
   could end a new session. Require the operator to repeat the tested plan
   if a start intervenes before dispatching ordinary apply. If state advances
   while that apply is queued or testing, refuse it under the shared lock.
   Compare current HCP state creation time to the GitHub dispatch creation
   time before submitting ordinary apply. Use read-only workflow run metadata,
   fail closed on ambiguous timing and coordinate session ownership before
   any start or stop.

## Plan the start

Use SHA-pinned actions, checkout without persisted credentials, `contents: read`,
the existing [Terraform pin](../../infra/dev-host/.terraform-version) and
[provider lock](../../infra/dev-host/.terraform.lock.hcl). Require current
`refs/heads/main` and the protected `development` environment. Verify the
live main SHA before accessing HCP and again before submitting work. Restrict
the environment to main. Only the plan step receives `TF_API_TOKEN_PLAN`,
only the apply step receives `TF_API_TOKEN_APPLY`. These are powerful team tokens,
as [documented](../../runbooks/bootstrap-hcp-aws.md). Preserve HCP remote
execution, disabled auto-apply, AWS phase roles and existing policy gates.
GitHub receives no AWS credentials or SSH keys. No local apply, direct
EC2 operation or change to deployment role permissions is in scope.

Use a reviewed Python helper under `scripts/` to enforce scope in both
start steps. Neither step calls a test suite, installs manifest dependencies,
polls CI, checks a success badge or restores a build.

1. Resolve the expected organization and `gptclaw-dev-host` only. Read the
   current [state version metadata](https://developer.hashicorp.com/terraform/cloud-docs/api-docs/state-versions)
   and [outputs](https://developer.hashicorp.com/terraform/cloud-docs/api-docs/state-version-outputs).
   Require a completed deployment, a valid `deployment_revision` and the
   retained `android_runner` identity. Reject a pending rotation handoff.
   Never download a state file. The output's `requested_state` can be stale
   after the shutdown timer fires.
2. Require the deployment SHA to be a main ancestor with the same
   `infra/dev-host` Git tree as current main, including the lock and all
   bootstrap inputs. Compare object IDs, never execute an old checkout.
   This lets unrelated app or docs merges proceed. If the tree differs,
   reconcile through the tested workflow. Feed the deployed SHA back as
   `deployment_revision` for this operation only. Record the actual current
   workflow SHA separately. This preserves deployment tags without ignoring
   changes to them.
3. From clean `infra/dev-host`, initialize HCP with the read-only lockfile.
   Set `android_runner_state=running` and `android_key_rotation=none` only
   for the remote plan. Use a normal, fully refreshed
   [HCP saved plan](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/run/cli#remote-saved-plans)
   via `terraform plan -input=false -out="$RUNNER_TEMP/android-start-$GITHUB_RUN_ID/start.tfplan"`.
   No target, replacement, disabled refresh, variable file or caller flags.
   Keep the CLI reference in a private job directory. Bind the run and
   its unchanged workspace state to the receipt.
4. Inspect the [structured plan](https://developer.hashicorp.com/terraform/internals/json-format#plan-representation)
   in memory with `terraform show -json` on the private reference. Use the
   same allowlist at plan and apply. Reject missing, ambiguous, incomplete,
   errored or unsupported results and failed checks.

| Evidence | Permit |
|---|---|
| Refreshed identity | Same account, region, instance ID in the retained output, `aws_instance.android_runner` and its state resource, same encrypted root volume ID before and after. Require the existing lifecycle guards. |
| Managed changes | Exactly one `update` at `aws_ec2_instance_state.android_runner`. Only `state` changes from `stopped` to `running`. Keep `force=false` and IDs fixed. All other managed resources must be no-ops. |
| Outputs and observations | Allow only `android_runner.requested_state` moving to `running` or already set. Allow read-only data refresh and expected observed runner power and transient address changes after shutdown. Reject unexplained drift, unknown identity or scope, other outputs, moves, imports, deferred actions, forgets and replacements. |
| Already running | Refreshed state confirms the same instance is running with no pending mutations. Return success without an apply receipt. Pending, stopping, missing or inconsistent resources require fresh inspection. |

The [pinned provider](https://github.com/hashicorp/terraform-provider-aws/blob/v6.68.0/internal/service/ec2/ec2_instance_state.go)
reads EC2 state for the existing ID. Preserve [the runner's](../../infra/dev-host/android-runner.tf)
`prevent_destroy` and narrow public-IP drift rule. The third protected plan verified
the host's observed disk tag refresh and passed the complete plan inspection.

### Separate project volume observation

The [development host](../../infra/dev-host/compute.tf) has no inline
`ebs_block_device` configuration. The [pinned provider](https://github.com/hashicorp/terraform-provider-aws/blob/v6.68.0/internal/service/ec2/ec2_instance.go#L2076-L2175)
also reads the attached volume into that computed field. Its nested `tags`
can include or omit defaults. The [project volume and attachment](../../infra/dev-host/storage.tf)
are managed separately. A tag refresh in the host's copy is eligible only
when the structured plan proves all of the following.

- The host, volume and attachment each have identical before and after
  values and a `no-op` action. The volume and attachment have no drift.
- The host observation matches the refreshed host. It shows one retained
  device before and after. Only `tags` or `tags_all` can differ. Verify
  host and volume IDs against the unchanged outputs and attachment, the
  device path, encryption, retention, type, size, key and performance settings.
- Refreshed `tags_all` matches the volume's full map at the deployed revision.
  The older copy may differ only in its revision SHA. Both `tags` maps must
  include the volume's explicit tags and match their respective full maps
  for every included entry. No tag write is permitted.

Include the verified device observation in the receipt digest and repeat
the checks at confirmation. A mismatch, additional device, unrecognized
difference or incomplete evidence still blocks the operation.

## Review and apply

The operator confirms the permitted operation at dispatch. The exact plan
review is automated for this one job. Ordinary development and federation
deployments retain their existing reviews and tests.

1. Issue a receipt only after the full plan passes inspection and the input
   state remains current. Pass it directly to the next step using a GitHub
   step output. Bind it to the repository, workflow, dispatch, attempt, SHA,
   workspace, state, deployed revision, HCP run, configuration, plan, identities,
   approved change and full plan digest. Publish no artifact or plan file.
2. With the apply credential, recheck the receipt origin, age, current main,
   deployment and HCP identity. Verify the saved reference, then inspect
   the same remote plan again with `terraform show -json`. No second plan
   is created. Require matching digests and a confirmable
   [saved HCP run](https://developer.hashicorp.com/terraform/cloud-docs/api-docs/run)
   in the same workspace. Reject contradictory flags, policy overrides,
   missing required identities and changed state.
3. Only then submit `POST /runs/:run_id/actions/apply` once. Poll the same
   run with a deadline and check the resulting state and runner output.
   Never resubmit after an uncertain response.
   [HCP discards stale saved plans](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/run/modes-and-options#saved-plans).
   A final cleanup step removes this job's temporary reference.

## Implementation and rollout

The [entry point](../../scripts/android_start.py) uses a
[standard-library client](../../scripts/lib/android_start_api.py) and
[plan checks](../../scripts/lib/android_start_plan.py). The job has a 15-minute
deadline. The ordinary apply guard continues to reject a deployment overtaken
by a newer state during tests. Only the ordinary apply job needs read access
to GitHub Actions metadata.

The project owner approved the one-job start on 2026-12-18. A reviewed
change can suspend confirmation by setting `APPLY_ENABLED` to `False`.
Offline tests use synthetic HCP responses. Live acceptance requires a
confirmed start and private verification.

## Operations and recovery

- Keep API requests bounded and credentials scoped to the intended host.
  Never forward authorization headers to redirected storage. Suppress raw
  CLI output, plan JSON, response bodies, environment and debug traces.
  Clean private temporary files on exit. Always summarize the actor, SHAs,
  stage, elapsed times, safe reason and available GitHub/HCP links.
  For drift, report only resource addresses from the checked-in inventory
  and reviewed field labels, including known EBS device attributes.
  Hide values, unrecognized names and tag keys. Diagnostic labels never
  authorize changes.
- From forge-dev follow the [private connection procedure](../../runbooks/android-emulator-runner.md#connect-and-verify).
  Verify saved SSH trust, host identity, active timer and loopback tunnel,
  then `sys.boot_completed=1` on `127.0.0.1:15555`. If unreachable, report
  EC2 and Android outcomes separately. Preserve disk and session data.
- To roll back, stop new dispatches, reconcile outstanding runs, discard
  unconfirmed start plans through reviewed controls and revert only the
  workflow changes and helper in a reviewed PR. Restore the original lock
  once active jobs drain. No state move, new workspace or IAM change. Reverting code
  does not stop the instance. With the session released, use
  the [tested stop procedure](../../runbooks/android-emulator-runner.md#provision-and-startstop).

## Further CI improvements

After the first live start, time each suite by name and emit a redacted
summary even on failure. In the December 15 sample, the template, repository,
worktree and credential suites together took about **20m 38s**, inferred from
the 56 sequential test summaries and checker order. Confirm this with named
timings before splitting slow suites into isolated parallel jobs. Compare the
same revision, test inventory, wall time and runner minutes. Keep a single
required result that fails on missing, failed or cancelled suites. Preserve
the full local command and existing PR and deployment gates.

Both Terraform workflows also run the checker on overlapping paths such as
`scripts/**`. Investigate duplicate work after measuring it. Defer cross-workflow
result reuse and path pruning until coverage and trust equivalence can be
demonstrated. Neither optimization is needed for Android startup.

## Traceability

| Requirements | Mechanism | Tasks | Acceptance |
|---|---|---|---|
| R1 | Dedicated manual dispatch independent of CI | T2, T4, T5 | AC1, AC4 |
| R2 | Deployed tree, identity and permitted change | T3, T4, T5 | AC2, AC3, AC5 |
| R3 | Shared remote lock and protected confirmation of one saved run | T2, T3, T4, T5, T6 | AC1, AC3, AC6 |
| R4 | Existing quality prerequisites, private access and stop procedure | T2, T4, T5, T6 | AC4, AC5 |
| R5 | Timings, private readiness and recovery | T3, T4, T5, T6 | AC1, AC5, AC6 |
