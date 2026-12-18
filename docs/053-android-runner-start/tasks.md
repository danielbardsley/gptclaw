# SPEC-053 tasks — Start the Android runner

**Live verification pending · OPS-005 · 2026-12-18 · Owner — project owner**

[Specification](spec.md) · [Technical design and traceability](technical-design.md)

## Planning

- [x] **T0** — Inspect the workflows, checker, pinned configuration, runner
  lifecycle, existing approvals and job timings at the revisions linked in
  the [analysis](technical-design.md#observed-pipeline). Document the
  start-only exception and keep every other Terraform operation tested.
- [x] **T1** — The project owner selected the start-only scope and requested
  implementation of SPEC-053 on 2026-12-16. This approves the specification
  and authorizes implementation. The project owner subsequently
  authorized publication and merge. Live start remains pending.

## Implementation after authorization

- [x] **T2** — Add manual start plan/apply routing, shared remote concurrency,
  current-main and environment checks. Keep the existing quality dependencies
  intact. Add new workflow paths to development PR and push coverage.
  Update the [Android runbook](../../runbooks/android-emulator-runner.md) and
  [repository workflow list](../../README.md) to explain plan review, default
  stop behavior, session ownership and the tested fallback. R1, R3, R4 / AC1, AC3, AC4.
- [x] **T3** — Implement deployment tree and identity comparison, fixed inputs,
  full remote refresh, plan allowlist, short-lived receipt and single-run
  confirmation. Bound waits and reconcile unknown outcomes. Keep apply
  unavailable until protected plan compatibility is verified. Add sanitized
  timing and refusal summaries. R2, R3, R5 / AC2, AC3, AC6.
- [x] **T4** — Add offline routing, helper and recovery tests to the full
  checker. Review and merge through a PR with the existing gates. Before
  changing lock placement, drain older deployment runs. R1–R5 / AC1–AC4, AC6.

### Verification for T4

1. Exercise workflow jobs and dependencies for each row of the
   [routing table](spec.md#why-a-separate-start-action). Simulate absent,
   pending, failed, cancelled, skipped and passing quality. Check simultaneous
   CI/start, competing protected jobs, a changed main SHA, and an ordinary
   apply waiting while a start occurs. Reject untrusted events and leaked
   Android inputs. No CI outcome may enable any other shortcut.
2. Use synthetic plan and API fixtures. Cover timer-induced shutdown with
   stale requested state, unchanged infrastructure after an app merge,
   changed root tree, already running, transitional state, missing or changed
   disk/instance, tag drift, stop, rotation, extra changes, unknown actions,
   malformed responses and denied access. Assert zero apply calls on refusal.
3. Exercise invalid or expired provenance, wrong confirmation, substituted plan,
   intervening state change, stale HCP status and replay. Simulate timeout
   before and after confirmation. Assert at most one submission, safe
   reconciliation and redaction using synthetic markers.
4. Run the [repository gates](../../AGENTS.md#commands-and-quality-gates)
   for implementation. Use the prepared Python 3.12 environment, shell
   syntax checks for changed Bash, `./scripts/check-repository.sh`, focused
   new tests, `git diff --check` and `git diff --cached --check`. In
   `infra/dev-host` use pinned Terraform format, backend-free initialization
   with the read-only lock, validation and tests after inspecting provider
   declarations. Retain the [mocked lifecycle tests](../../infra/dev-host/tests/android-runner.tftest.hcl)
   and real local cloud-init rendering. Record local and CI outcomes
   separately. Keep these checks out of the start job. Ordinary
   dispatches continue to run their full quality jobs.

## Protected trial and acceptance

- [ ] **T5** — Under authorized operating scope, identify a pre-existing
  synthetic marker or place one before a tested stop. Verify the protected
  plan on merged main with the retained runner stopped. Confirm the existing
  permissions, saved-plan status, expected real refresh fields, unchanged
  deployment tags and single allowed update. If the plan cannot be proved
  safe, refuse the start. Move from the initial two-dispatch trial to the
  reviewed single-job implementation. Confirm the first live start by
  manual dispatch on the merged revision. Capture job times,
  concurrent CI behavior, HCP outcome, unchanged identity, strict private
  access, boot, timer and a retained synthetic marker. R1–R5 / AC1–AC3, AC5.
- [ ] **T6** — Verify a second start makes no changes. Close only owned tunnels,
  coordinate with other users, then run a tested stop plan and confirmed
  apply. Verify stopped state. Rehearse rollback and timeout recovery with
  fixtures. Record sanitized links, measurements, limitations and owner
  disposition in `acceptance.md`. Reconcile the catalogue after merge and
  acceptance. R3–R5 / AC4–AC6.

## Independent follow-up

- [ ] **T7** — If selected after startup works, add named suite timings and
  compare a bounded parallel CI trial with the serial baseline. Require
  identical coverage and failure gating, lower elapsed time and an explicit
  runner-cost comparison before adoption. Keep this outside AC1–AC6.

## Handover

[PR #131](https://github.com/danielbardsley/gptclaw/pull/131) merged as
`f6e63c9` after both Terraform checks passed. The PR records the local checks
and separate application CI failures. No development deployment was active
at the pre-merge check.

The [first T5 plan](https://github.com/danielbardsley/gptclaw/actions/runs/49919084616)
reached the drift check and failed there. The project owner supplied the
HCP plan log. It recorded refresh updates on the Android power resource and
`aws_instance.dev_host`, with just one proposed update to Android power,
no additions or removals and all 15 outputs unchanged. The log omitted the
refreshed field names. No receipt was issued and apply was skipped.

After [PR #132](https://github.com/danielbardsley/gptclaw/pull/132), the
[second T5 plan](https://github.com/danielbardsley/gptclaw/actions/runs/49939164081)
at `9f4200c` identified `aws_instance.dev_host.ebs_block_device`. It issued
no receipt and skipped apply. That run did not identify the nested change.

On 2026-12-17 the project owner approved checking a
[verified tag refresh](technical-design.md#separate-project-volume-observation)
and reporting safe nested field names. [Offline tests](../../scripts/tests/test_android_start.py)
use synthetic examples.

Following [PR #133](https://github.com/danielbardsley/gptclaw/pull/133), the
[third plan](https://github.com/danielbardsley/gptclaw/actions/runs/49961833106)
at `b631a1f` verified the tag-only observation and the start-only plan.
It failed during the subsequent metadata or receipt processing. The log
does not identify the missing field or operation. No apply was submitted.

The project owner requested a single manual start on 2026-12-17. This
supersedes the two-dispatch design for Android starts only. Keep the
same protected path, exact confirmation, receipt and double inspection.
T5 remains open for the first verified live start. Follow
the [runbook](../../runbooks/android-emulator-runner.md#start-the-retained-android-runner).

Local verification of the single-job draft on 2026-12-17 passed all 27
focused Android start tests and the full repository checker (1,068 tests
across 57 suites, including the focused tests). The workflow passed schema
validation and the changed documents passed relative-link review. The
synthetic confirmation tests exercise the enabled path in isolation.
The development and federation workflows and Terraform files are unchanged.

On 2026-12-18 the project owner approved enabling the manual start and
merging after both Terraform checks pass. All 28 focused tests passed
with the committed activation setting, including a rollback test that
suspends starts. The project owner chooses when to dispatch the first
start. The protected start and private readiness checks remain open.
