# SPEC-053 — Start the Android EC2 instance without running the build

**Implementation authorized · OPS-005 · 2026-12-16 · Owner — project owner**

[Technical design and measurements](technical-design.md) · [Tasks](tasks.md) ·
[Platform architecture](../platform/architecture.md)

## What changes for the operator

The [Start Android runner](../../.github/workflows/android-runner-start.yml) workflow has two manual steps. Neither
runs or waits for tests.

1. On current `main`, run **plan**. Review the linked HCP Terraform plan for
   `forge-android-01`. If the instance is already running, skip apply and go
   straight to [private verification](../../runbooks/android-emulator-runner.md#connect-and-verify).
2. If the only change is starting the stopped instance, run **apply** with
   the plan's GitHub run ID and the existing `gptclaw-dev-host` confirmation.
   Verify Android readiness from forge-dev after the start succeeds.

This exception covers **starting the existing instance only**. The project
owner approved the scope and requested implementation on 2026-12-16.
Apply remains disabled until the protected trial and reviewed activation.
[PR #131](https://github.com/danielbardsley/gptclaw/pull/131) merged.
The [first protected plan](tasks.md#handover) stopped on unexpected drift.
Live start and acceptance remain pending.

## Why a separate start action

In a [December 15 start](https://github.com/danielbardsley/gptclaw/actions/runs/49665274105),
the repository checker took **43m 06s**. The protected apply job took
**2m 41s**. The current workflow repeats the checker for plan and apply.
That same start updated 16 managed resources, including revision tags on 15.
Selecting `running` alone cannot prove a change is limited to starting one
instance. The [design](technical-design.md#observed-pipeline) explains both
the delay and the scope check.

| Requested action | Route | Tests before remote work |
|---|---|---|
| Plan a start of the retained runner, then apply that reviewed start | New **Start Android runner** workflow | None in either dispatch |
| Already running | Same start plan, report current state and finish | None, no apply |
| Stop the runner, stage or retire a key, provision, replace or repair | Existing development host workflow and applicable operating approvals | Full quality job must pass before each plan and apply |
| Any other development host operation, including an ordinary dispatch with `running` and `none` | Existing development host workflow | Full quality job must pass before each plan and apply |
| Account federation | Existing isolated federation workflow | Full quality job must pass before each plan and apply |
| Pull requests and pushes to `main` | Existing CI triggers, extended to cover the new workflow | Preserve coverage, no deployment |

## Requirements

- **R1** — Make the two start dispatches independent of every test job, test
  result, cache and build artifact. They must work with CI absent, pending or
  failed. Keep setup, authentication, plan review and scope enforcement. Do
  not expose a general skip switch, instance selector or Terraform arguments.
- **R2** — Permit only an in-place `stopped` → `running` update of
  `aws_ec2_instance_state.android_runner` for the same retained EC2 instance
  and encrypted root disk. Fix key rotation to `none`. No provisioning, tag
  edits, access changes, other infrastructure changes or replacement. On
  unexpected changes or uncertain identity, stop with a reason and direct
  the operator to the tested workflow. Never retry there automatically.
- **R3** — Preserve committed code → GitHub Actions → HCP Terraform → AWS,
  current `main`, protected `development`, separate phase credentials, exact
  apply confirmation and applicable reviewer gates. Apply only the reviewed
  start plan. Refuse stale, mismatched, superseded or replayed requests.
  Serialize remote work with ordinary development host operations, while
  keeping their tests outside the deployment lock.
- **R4** — Preserve the full test prerequisites for every other Terraform
  operation. Keep the ordinary stopped default, the running-only key rotation
  procedure and the existing four-hour shutdown timer. Leave IAM, network,
  bootstrap, storage, production and federation isolation unchanged.
- **R5** — Report elapsed times, result, revision and GitHub/HCP links without
  sensitive output. Distinguish EC2 state from emulator readiness. Preserve
  shared sessions, synthetic data and private access. Give a safe next step
  on failure, timeout or uncertain completion.

## Acceptance criteria

| ID | Observable result and evidence | Requirements |
|---|---|---|
| AC1 | Workflow dependency tests show no test invocation, prerequisite or result lookup for either start dispatch. A protected trial proceeds while unrelated CI runs. Record both job timelines. Proposed target is under five minutes combined execution for an uncontended start, including HCP execution. Report queues, human review and boot time separately. | R1, R3, R5 |
| AC2 | Synthetic plan fixtures accept only the exact transition or a verified already-running result. Missing or changed identity, a tag-only side effect, rotation, stop, replacement, unrelated update or indeterminate plan produces zero apply requests. | R2 |
| AC3 | Wrong ref, stale revision, invalid confirmation, expired or foreign plan, changed state, replay and competing dispatches cannot produce an unauthorized or overlapping apply. Record negative fixtures and protected run provenance. | R2, R3 |
| AC4 | CI exercises the routing table. A failing or skipped quality job blocks plan and apply in both existing workflows, including ordinary `running` requests. Start workflow edits trigger full CI. PRs and pushes cannot reach protected credentials. | R1, R4 |
| AC5 | From stopped, a reviewed start shows one managed update, unchanged instance and disk, no unrelated changes and no tests. Verify strict private SSH from forge-dev, the active timer, selected-device Android boot and retained synthetic data. A second start reports already running without a reboot or timer reset. Finish through the tested stop procedure when the session is free. | R2, R4, R5 |
| AC6 | A simulated lost response is reconciled by run ID without a second apply. Inspect sanitized success and failure summaries, demonstrate fallback to the tested route, and verify that reverting the workflow needs no state migration. | R3, R5 |

The first live milestone is one authorized stopped-to-running transition
followed by private Android readiness. Keep [runner acceptance](../051-android-emulator-runner/tasks.md)
and app acceptance separate. The [plan confirmation mechanism](technical-design.md#review-and-apply)
and timing target require verification in the protected trial. Record CI, live evidence and owner acceptance separately
before marking this feature Delivered.
