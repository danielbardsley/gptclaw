# SPEC-053 — Start the Android EC2 instance without running the build

**Implementation authorized · OPS-005 · 2026-12-16 · Owner — project owner**

[Technical design and measurements](technical-design.md) · [Tasks](tasks.md) ·
[Platform architecture](../platform/architecture.md)

## What changes for the operator

The project owner requested one manual Android start job on 2026-12-17.
The [Start Android runner](../../.github/workflows/android-runner-start.yml)
workflow is separate from the ordinary development and federation pipelines.

1. On current `main`, enter `gptclaw-dev-host` and select **Run workflow**.
   This confirms only a start of the existing `forge-android-01` instance.
2. The job checks the exact HCP plan twice and submits that saved run only
   for an in-place transition from stopped to running. A running instance
   keeps its original shutdown time. No test, second dispatch or operator
   plan ID is involved.
3. [Verify Android readiness](../../runbooks/android-emulator-runner.md#connect-and-verify)
   from forge-dev. The shutdown timer runs from boot and allows four hours.

The [protected trials](tasks.md#handover) explain why this revision replaces
the two manual dispatches in the original design. The project owner
approved activation on 2026-12-18. Live acceptance remains pending.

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
| Start the retained runner | **Start Android runner** checks and confirms one saved plan | None |
| Already running | Same start plan, report current state and finish | None, no apply |
| Stop the runner, stage or retire a key, provision, replace or repair | Existing development host workflow and applicable operating approvals | Full quality job must pass before each plan and apply |
| Any other development host operation, including an ordinary dispatch with `running` and `none` | Existing development host workflow | Full quality job must pass before each plan and apply |
| Account federation | Existing isolated federation workflow | Full quality job must pass before each plan and apply |
| Pull requests and pushes to `main` | Existing CI triggers, extended to cover the new workflow | Preserve coverage, no deployment |

## Requirements

- **R1** — Keep the single start job independent of every test job, test
  result, cache and build artifact. It must work with CI absent, pending or
  failed. Keep setup, authentication and automated plan verification. Do
  not expose a general skip switch, instance selector or Terraform arguments.
- **R2** — Permit only an in-place `stopped` → `running` update of
  `aws_ec2_instance_state.android_runner` for the same retained EC2 instance
  and encrypted root disk. Fix key rotation to `none`. No provisioning, tag
  edits, access changes, other infrastructure changes or replacement. On
  unexpected changes or uncertain identity, stop with a reason and direct
  the operator to the tested workflow. Never retry there automatically.
- **R3** — Preserve committed code → GitHub Actions → HCP Terraform → AWS,
  current `main`, protected `development`, separate phase credentials, exact
  apply confirmation and applicable reviewer gates. Apply only the saved
  plan verified by this job, without a separate human plan review for this
  operation. Refuse stale, mismatched, superseded or replayed requests.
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
| AC1 | Workflow dependency tests show no test invocation, prerequisite or result lookup for the start job. A protected trial proceeds while unrelated CI runs. Record both job timelines. Proposed target is under five minutes execution for an uncontended start, including HCP execution. Report queues, human review and boot time separately. | R1, R3, R5 |
| AC2 | Synthetic plan fixtures accept only the exact transition or a verified already-running result. Missing or changed identity, a tag-only side effect, rotation, stop, replacement, unrelated update or indeterminate plan produces zero apply requests. | R2 |
| AC3 | Wrong ref, stale revision, invalid confirmation, expired or foreign plan, changed state, replay and competing dispatches cannot produce an unauthorized or overlapping apply. Record negative fixtures and protected run provenance. | R2, R3 |
| AC4 | CI exercises the routing table. A failing or skipped quality job blocks plan and apply in both existing workflows, including ordinary `running` requests. Start workflow edits trigger full CI. PRs and pushes cannot reach protected credentials. | R1, R4 |
| AC5 | From stopped, a confirmed start shows one managed update, unchanged instance and disk, no unrelated changes and no tests. Verify strict private SSH from forge-dev, the active timer, selected-device Android boot and retained synthetic data. A second start reports already running without a reboot or timer reset. Finish through the tested stop procedure when the session is free. | R2, R4, R5 |
| AC6 | A simulated lost response is reconciled by run ID without a second apply. Inspect sanitized success and failure summaries, demonstrate fallback to the tested route, and verify that reverting the workflow needs no state migration. | R3, R5 |

The first live milestone is one authorized stopped-to-running transition
followed by private Android readiness. Keep [runner acceptance](../051-android-emulator-runner/tasks.md)
and app acceptance separate. The [plan confirmation mechanism](technical-design.md#review-and-apply)
and timing target require verification in the protected trial. Record CI, live evidence and owner acceptance separately
before marking this feature Delivered.
