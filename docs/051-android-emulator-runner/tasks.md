# Android runner tasks

Owner: project owner. Date: 2026-10-30. Implementation/provisioning authorized;
replacement booted; guard restoration and app testing in progress. [Spec](spec.md) · [Design](technical-design.md)

- [x] **T1:** Inspect existing host, storage, IAM and deployment path. Preserve
  unrelated branch/untracked work in an isolated `codex/` worktree. Record the
  owner's separate-runner and pipeline-only authorization. ER-01,02 / AC-01.
- [x] **T2:** Add bounded bootstrap and immutable Android/Tailscale artifact
  pins, separate forge/KVM setup, private SSH and four-hour stop timer. Preserve
  package license notices and make license acceptance explicit. ER-03–05 / AC-02,03,05.
- [x] **T3:** Add separate protected M7i compute and instance-state resources,
  non-secret outputs and protected workflow state input. ER-01–05 / AC-01,02,05.
- [x] **T4:** Run meaningful synthetic bootstrap tests, Terraform checks and
  existing repository gates. Review complete source diff and open PR. Local
  checks and CI are distinct. ER-01–05 / AC-01–03,05.
- [ ] **T5:** Review/merge using existing gates; inspect protected remote plan,
  apply only the additive runner changes, and verify private access/KVM/Android,
  stop/start and retained fixture data. Record sanitized revision/run/evidence
  links. ER-01–06 / AC-01–05.
- [ ] **T6:** Install Dogstats and capture actual screens against the original
  design. Return to simplifying and repairing the core walk flow; do not add
  general runner/platform features. ER-06 / AC-04.

## Restart blocker (November 1, 2026)

Guard restoration merged in PR #112 as `7b5fe51`. The protected
[restart plan](https://github.com/danielbardsley/gptclaw/actions/runs/41313415827)
passed quality checks, then refused Android-instance destruction under
`prevent_destroy`. No apply ran. The narrow correction ignores observed
public-IP association drift while retaining the creation setting, existing
guards and explicit state resource. Pinned provider/AWS behavior supports this
likely cause, but the failed plan omits the specific replacement field and live
read-only inspection was denied by the host role. Permissions were not changed.

Local pinned Terraform format/validation, all 31 mocked Terraform cases, six
offline runner tests and whitespace checks pass. The broader repository gate
is still pending. The additional mocked stop/restart runs check instance identity
retention; they cannot prove AWS refresh behavior. T5/AC-05 remain open: a fresh reviewed zero-destruction remote
plan, protected apply and actual retained-data restart are required.

## Earlier evidence (October 31, 2026)

- [PR #109](https://github.com/danielbardsley/gptclaw/pull/109) introduced the
  runner. The project owner approved public publication and SDK terms. Its first
  boot failed before Tailscale installation at `sshd -t` because `/run/sshd` was
  missing. The operator confirmed that exact failure through SSM.
- [PR #111](https://github.com/danielbardsley/gptclaw/pull/111), merged as
  `379fc9f`, creates the SSH runtime directory before validation and uses supported
  cloud-init `sudo: null`. The owner superseded the manual repair proposal with
  an approved one-time runner/root-disk replacement through the protected pipeline.
- Local six-test bootstrap suite, Terraform format/validate, all 29 mocked-AWS
  tests with real cloud-init rendering, Bash syntax and whitespace checks passed.
  The broad local checker completed exit 0, but source changed during that run;
  this is diagnostic evidence rather than a frozen-final-head claim. Exact-head
  protected CI on PR #111, the plan and apply passed the full repository and
  Terraform checks. Unchanged generated-template dependency audit failures remain
  separate; no advisory suppression or exception renewal was introduced.
- [Remote plan](https://github.com/danielbardsley/gptclaw/actions/runs/41218238098)
  and [apply](https://github.com/danielbardsley/gptclaw/actions/runs/41223764115)
  used `379fc9f`, state **running**, with 2 additions, 14 tag-only updates and 2
  destructions: the failed Android instance and its Terraform state resource.
  HCP [apply run](https://app.terraform.io/app/Bardsley/gptclaw-dev-host/runs/run-WBWyfSrF2cVmyEsc).
  Failed instance `i-00eecaeb4e941cf5e` was removed; replacement is
  `i-0128be3340461d289`. Existing host and project storage were not replaced.
- Replacement enrolled privately as `forge-android-01.tail8c3304.ts.net`.
  Unprivileged SSH verified forge's KVM read/write access, active emulator service,
  `sys.boot_completed=1`, loopback-only emulator/ADB ports and scheduled stop timer.
  An actual Android launcher screenshot was captured and inspected locally.
  No screenshots containing credentials/private data were published. Fresh SSH
  host-key trust used first-use enrollment on the private node; subsequent SSH
  requires that key.
- The one-replacement lifecycle exception has expired. This follow-up restores
  destruction/user-data drift guards, pending its merge. No further apply until
  those guards are restored on main. Live APK/core-flow testing is now the next
  activity; stop/start retention, timer shutdown and app acceptance remain pending.

T5 remains open because retained-data stop/start and observed automatic shutdown
have not been demonstrated. T6 requires actual Dogstats interaction and private
API/issuer observations; Android boot alone does not complete it. Physical GPS,
battery and background qualification are not established by this emulator.

## Project guidance extension — ER-07 / AC-06

- [x] G1: Inspect branches and PRs; use merged #109/#111/#112 contract and retain
  deployment/app/physical acceptance distinctions.
- [x] G2: Add versioned portable runner guidance to both creation paths and mobile
  applicability, preserving published application releases and existing projects.
- [x] G3: Adapt Dogstats guidance in an isolated worktree; preserve existing
  uncommitted UI work, provenance and app acceptance records.
- [x] G4: Verify generated guide/provenance/links, provider parity and repository
  checks; record results and publish separate reviewable PRs.

Guidance verification and PR references: [acceptance evidence](project-guidance-acceptance.md).

## December 11 usage clarification

The project owner reconfirmed development on forge-dev and native Android testing
on the existing forge-android appliance. The runbooks now distinguish source/build
orchestration from remote emulator operation, current readiness from historical
boot evidence, and initial provisioning from retained-instance state changes.
The new DogStats source monorepo needs its own build/binding/access prerequisites;
old walk-app paths and test results are historical, not inherited setup.
This is a documentation update. No runner start/stop, deployment, APK installation
or Android acceptance was performed; T5 and T6 remain pending.

Documentation verification: all 10 focused repository-guidance tests passed,
changed local Markdown links resolve, and Git whitespace checks passed. The
DogStats project-specific skill also passed the skill-creator validator; shared
skill materialization preview remained unchanged. Full repository/Terraform,
application builds and device checks were not run for this documentation change.

## Dedicated key rotation (December 11, 2026)

- [x] **T7 / ER-03:** Replace only the reviewed client public key in source,
  document the forge-owned directory outside project checkouts and implement
  the protected stage/retire handoff and unprivileged account installer.
  Local Terraform formatting and validation, 35 Terraform tests with mocked
  AWS and five synthetic rotation tests passed. The new key file permissions
  and public fingerprint were checked locally. The private tailnet peer was
  offline and direct instance state inspection was denied to the host role.
- [ ] **T8 / AC-03:** Record review and protected plan/apply links for each
  phase, retained instance identity, desktop recovery and verified host trust,
  fresh dedicated login before and after retirement, and final stop. See the
  [operator procedure](../../runbooks/android-emulator-runner.md#rotate-the-dedicated-key-on-the-retained-runner).
  Staging and the retirement plan passed. Retirement, both post-rotation
  logins and the final protected stop remain open. T5 and T6 are separate.

## December 12, 2026 dispatch correction (T8 / AC-03)

[PR #123](https://github.com/danielbardsley/gptclaw/pull/123) merged as
`f41053c`. The [first staging dispatch](https://github.com/danielbardsley/gptclaw/actions/runs/48936714812)
selected `running` and `stage`. The stopped mock fixture inherited the stage
input and correctly rejected rotation on a stopped instance. The quality job
failed before remote planning. No apply or account change occurred.

The workflow now passes the two inputs only to the protected Terraform plan
and apply steps. Local reproduction with the original environment failed as
observed. With the corrected environment all 35 mocked Terraform cases passed,
including stopped-state rejection. The new test-step guard rejected each leaked
input separately. Both protected steps retained the requested state and all
three rotation choices in the local workflow check. At this point T8 needed a
fresh plan on the corrected main revision and the remaining live evidence.

## December 15, 2026 key rotation evidence (T8 / AC-03)

[PR #123](https://github.com/danielbardsley/gptclaw/pull/123) introduced the
account installer. [PR #126](https://github.com/danielbardsley/gptclaw/pull/126)
isolated dispatch inputs from the tests. The protected runs below use
[revision `177fd7d`](https://github.com/danielbardsley/gptclaw/commit/177fd7dfe15867d88c93b68413fca1bd9e1abc39)
on `main` and retain `forge-android-01` (`i-0128be3340461d289`).

| Phase | GitHub Actions | HCP Terraform | Result |
|---|---|---|---|
| Stage plan | [49133856814](https://github.com/danielbardsley/gptclaw/actions/runs/49133856814) | [Plan](https://app.terraform.io/app/Bardsley/gptclaw-dev-host/runs/run-wmSdpDcTprb4FXHJ) | Start the retained runner and update revision tags. |
| Stage apply | [49605835269](https://github.com/danielbardsley/gptclaw/actions/runs/49605835269) | [Apply](https://app.terraform.io/app/Bardsley/gptclaw-dev-host/runs/run-h3qi4khQokR96YGt) | 16 in-place updates, no additions or destructions. |
| Retirement plan | [49619736086](https://github.com/danielbardsley/gptclaw/actions/runs/49619736086) | [Plan](https://app.terraform.io/app/Bardsley/gptclaw-dev-host/runs/run-49ronYKYfqry7irr) | Only the rotation output changes from `stage` to `retire`. |

The staging plan passed after HCP service resumed. An isolated Git worktree
fixture failed before deployment during the first staging apply workflow. The
single test passed locally. The unchanged retry passed the repository checks
and all 35 Terraform tests. The apply matched the plan, including both artifact
hashes.

The operator verified the instance ID and Ed25519 host fingerprint over
read-only SSM. The private SSH endpoint matched that fingerprint. On
`forge-dev`, the dedicated key and saved trust are owned by `forge` with
mode 0600 in `/home/forge/.ssh/forge-android-01/` (0700). The operator logged
in with the desktop identity, verified both downloads and staged the new key.
Two fresh strict SSH connections from `forge-dev` using only that key returned
the expected host, account and instance ID. The four-hour stop timer was active.
