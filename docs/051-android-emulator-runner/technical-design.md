# Android runner technical design

Owner: project owner. Date: 2026-10-30. Replacement Android boot verified; app acceptance pending.
[Specification](spec.md) · [Tasks](tasks.md)

Add separate compute in `infra/dev-host` using the existing subnet, zero-ingress
security group and development instance profile. The profile grants SSM and
audience-bound Tailscale federation, not project-volume or repository access.
Fresh federation enrollment uses a distinct hostname, `forge-android-01`, with
the existing `tag:gptclaw-dev` trust/ACL. The runner consequently shares that
development tag's access; a production or general multi-tenant runner is outside
scope. No new deployment-role permissions or self-management are proposed.

The Ubuntu image remains the current Canonical Noble x86_64 source. Explicit
`cpu_options.nested_virtualization = "enabled"` and M7i provide KVM; changing an
AMI alone cannot supply the missing CPU virtualization extensions. The existing
host's AMI/bootstrap/lifecycle guards and EBS resources stay untouched.

Separate cloud-init creates `forge`, installs distribution support libraries,
hardens SSH/firewall and configures KVM membership, the pinned Tailscale binaries,
and the existing federation helper. Its own checksum-pinned Android setup runs
as forge. No copied host credentials, backend containers or data-volume mounting.
Use a dedicated public SSH key for this task alongside the existing desktop
public key; private key material stays outside the repository. Connect from the
development host over Tailscale; ADB and emulator consoles stay loopback-only.

The runner does not need a GPU: use SwiftShader graphics with KVM CPU acceleration.
Keep 2 guest CPUs and 3 GiB guest RAM, enough host headroom for rendering. The
headless process is a systemd service as forge. SDK archives are immutable URLs
with SHA256 checks; package notices/licenses are retained. The project owner
explicitly accepted Android SDK terms for this runner on 2026-10-30; bootstrap
records that scoped acceptance and starts the fixture after installation.

An independent four-hour boot timer stops the emulator cleanly then shuts down
the instance (`instance_initiated_shutdown_behavior = "stop"`). An explicit
Terraform instance-state resource and protected workflow input control subsequent
start/stop; default dispatch state is stopped. A running apply is deliberate and
may restart an auto-stopped runner. Storage/IPv4 charges are separate; this timer
is not a hard AWS billing cap. No new recurring automation service is introduced.

## Retained instance after automatic stop

The November 1 restart plan was blocked by `prevent_destroy`, before any apply.
The pinned AWS provider reads `associate_public_ip_address` from the current
primary-interface association and marks changes to that field as ForceNew.
EC2 releases an auto-assigned public IPv4 address on stop. This is the likely
source of a false-to-true replacement diff on an otherwise retained runner;
the failed plan did not identify the specific field, and the host role cannot
perform `ec2:DescribeInstances` to confirm the live attribute.

Keep the creation setting true, but ignore its later observed association along
with existing AMI/user-data drift. Keep `prevent_destroy = true`, the encrypted
root disk, existing ingress/identity policy and the explicit instance-state
resource. A new protected plan must show no replacement or destruction before
apply. Another unexpected diff remains a deployment blocker; do not remove the
guard or add broad ignore rules to make it pass. Mock stop/start tests verify
retained instance identity, but do not reproduce the real provider refresh.

Sources: [pinned provider read](https://github.com/hashicorp/terraform-provider-aws/blob/v6.68.0/internal/service/ec2/ec2_instance.go#L3362),
[pinned ForceNew schema](https://github.com/hashicorp/terraform-provider-aws/blob/v6.68.0/internal/service/ec2/ec2_instance.go#L250),
[AWS stop/start behavior](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/Stop_Start.html).

## Verification and operation

Local gates: pinned Terraform format/validate/test with mocked AWS and real local
cloud-init rendering; offline bootstrap tests; existing repository checker and
whitespace checks. Checksum-pin and path-safe archive extraction tests use tiny
synthetic archives, not cloud calls. Existing Terraform/provider pins remain.
These infrastructure conventions apply; application starter standards and app
tests do not substitute for infrastructure checks.

After review/merge, dispatch a protected remote plan and inspect resource actions:
no replacement/destruction of existing resources, no project-volume changes, no
IAM expansion. Dispatch apply with runner state running. Preserve revision and
GitHub/HCP links. Verify cloud-init, KVM access, tailnet reachability and SSH as
forge; confirm ADB listeners are loopback. Capture real boot/app
screenshots. Then stop/start through the same workflow and verify retained
synthetic fixture data. Distinguish local, CI, deployment and app evidence.

Rollback: stop the new runner through Terraform. Keep its encrypted disk for
diagnosis; removal/replacement needs a reviewed change to its destruction guard.
Do not alter or detach the development host's project volume. Restore source
with a targeted PR, preserving subsequent unrelated changes.

| Requirements | Mechanism | Tasks | Acceptance |
|---|---|---|---|
| ER-01,02 | Separate protected Terraform compute/state; existing pipeline | T1,T3,T5 | AC-01,02 |
| ER-03,04 | Minimal cloud-init, pinned artifacts, forge/KVM, private access | T2,T3,T4 | AC-02,03 |
| ER-05 | Independent disk, stop timer and protected state input | T2,T3,T5 | AC-02,05 |
| ER-06 | Actual Android interaction and private backend test | T5,T6 | AC-03,04 |

Sources: [AWS nested virtualization](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/amazon-ec2-nested-virtualization.html),
[Android acceleration](https://developer.android.com/studio/run/emulator-acceleration).

## First-boot recovery (October 31)

The initial runner failed at SSH validation before Tailscale installation because
`/run/sshd` was absent. The corrected template creates it explicitly and uses
cloud-init's supported `sudo: null` value. Local tests reproduce the missing
directory and safe retry without running privileged commands.

The owner requested recovery through automatic machine setup rather than manual
SSM commands. An approved one-time exception to **this runner's** destruction and
user-data-drift guards enables Terraform replacement with corrected cloud-init.
The project owner approved publication, merge after required gates, the scoped
replacement through the protected pipeline and subsequent guard restoration on
October 31. The remote plan and existing environment gates remain required. Create-before-destroy
keeps the failed instance until EC2 creation succeeds; bootstrap still requires
live verification. The failed runner's own root disk will be deleted. The existing
development host and project-volume guards remain unchanged. No IAM expansion.
The protected replacement apply completed; the new runner booted Android. This
follow-up restores the runner guards before any subsequent apply. The one-use
replacement exception has expired. See tasks for actual evidence and remaining
app/stop-start acceptance. See the [recovery procedure](../../runbooks/android-emulator-runner.md).

## Project guidance extension

ER-07 / AC-06 uses the fixed project_guidance resource mapping to copy
`templates/projects/engineering/android-emulator.md` into both creation paths
and provider packaging. Bump the engineering bundle to 1.2.0 and link the guide
from its applicability index and mobile standards. Root AGENTS already requires
reading that index. Keep instance recovery/history in the canonical runbook;
projects receive a self-contained routine testing interface and an upstream link.
Dogstats adopts a project-specific guide with existing local SDK/key paths,
package ID, private backend checks and current acceptance limitations.

Run planning/application creation regressions and the offline repository checker;
review documentation links and whitespace in both repositories. No Terraform,
SDK installation, private-key inspection or live emulator operation is needed.
Rollback is a targeted reviewed revert; previously created projects are unchanged.

## Retained-runner SSH rotation (ER-03 / AC-03)

The deployment roles cannot send SSM commands and the retained instance
ignores cloud-init updates. Keep infrastructure changes in the existing
protected pipeline. The optional running-only stage or retire input gives
the operator the instance ID, revision and digests of the reviewed installer,
public file and desktop key blob. Use these from the corresponding successful
apply. This is an operator check, not a signed authorization token. No SSH
credentials enter the workflow. Ordinary starts and stops default to none.

The [account installer](../../infra/dev-host/lib/rotate_android_key.py)
runs as forge through the existing private desktop session for staging.
It checks the runner identity, desktop entry and known key baseline, locks
the directory during reconciliation and atomically publishes a mode-0600
file, preserving other entries. Retire only from a fresh verified new-key
session after separate protected review. Evidence, failure handling and
rollback follow the [rotation procedure](../../runbooks/android-emulator-runner.md#rotate-the-dedicated-key-on-the-retained-runner).
