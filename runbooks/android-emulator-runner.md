# Private Android runner

[Scope/approval](../docs/051-android-emulator-runner/spec.md) ·
[Design](../docs/051-android-emulator-runner/technical-design.md)

One separate M7i instance runs Android; Dogstats remains on the existing host.
Only synthetic test data belongs on this appliance. No project volume, backend,
credentials or Tailscale state are copied.

## Development and test host contract

The project owner reconfirmed this split on December 11, 2026 (America/New_York):

| Host | Responsibility |
|---|---|
| forge-dev (existing development host) | DogStats monorepo, editing, Git, source checks, reviewed build orchestration, backend, database and retained project data |
| forge-android (`forge-android-01`) | Existing accelerated emulator, inspected APK installation, native interaction and private synthetic test evidence |

Invoke Android tests from forge-dev through the existing private SSH/ADB path.
Do not move the repository/backend/database to the runner or start a local emulator
on forge-dev as a fallback. The runner is a test appliance; it does not become an
APK compiler merely because it can run Android. Use the project's actual reviewed
build contract from forge-dev; JavaScript export is not an installable APK.

Before a session, read the project's local steering and Android skill, verify the
runner's current reachability and the exact APK/source/package/signing identity,
and select serial `127.0.0.1:15555` only after verifying its tunnel endpoint.
Historical Android boot evidence is not current readiness. If stopped, use the
protected state plan/apply procedure below within the authorized test scope;
require no replacement/destruction or unrelated changes. Do not use direct EC2
start/stop, remove guards or repair the host to bypass a failure.

For DogStats, start in `/srv/forge/projects/dogstats` on forge-dev. Follow
`docs/development.md` for the project-local SDK and build requirements and
`docs/android-testing.md` for inspection, installation and device evidence.
Only a successful `python3 checks/android_preview.py assemble` reports the
development APK path and SHA256. Use that exact candidate after checking its
package, version, signing identity and ABI. The `prepare` and `bundle` steps
alone do not produce an APK.

Use [the dedicated SSH identity and loopback tunnel](#connect-and-verify)
for normal sessions. The key and saved host trust live under
`/home/forge/.ssh/forge-android-01/`, independent of project recreation.
Check local SDK and platform-tools separately. For lost trust or a missing
key, follow [operator recovery](#rotate-the-dedicated-key-on-the-retained-runner).

Retain installed app data during upgrades. Exercise the selected approved product
journey and reopen its saved result; do not assume the old walk/notes journey is
the new scaffold's product specification. Keep bounded screenshots/logs private,
label emulator evidence, and report source, APK, install, journey and physical
qualification separately. Stop this runner through the protected workflow and
close only the session-owned tunnel when the test session ends. The four-hour
timer is a backstop, not completion evidence.

## Start the retained Android runner

**Rollout status — plan only.** Use the
[tested workflow](#provision-and-startstop) for an actual start until the
[protected trial](../docs/053-android-runner-start/tasks.md#protected-trial-and-acceptance)
verifies compatibility and a reviewed change enables apply.

Coordinate the shared test session first. Do not interrupt another user's
session. For the existing runner only, open **Actions → Start Android runner**
on current **main**. Both operations require the protected `development`
environment. Neither waits for CI. Remote operations share one lock with
ordinary development deployments.

1. Select **plan** and leave both apply fields empty. Keep the GitHub run ID
   and open the HCP plan from the summary. If already running, skip apply
   and [verify the private connection](#connect-and-verify). This does not
   reset the four-hour shutdown timer.
2. Require exactly one managed update to
   `aws_ec2_instance_state.android_runner` from stopped to running. Verify
   unchanged instance and encrypted disk, no key handoff and no unrelated
   updates. The requested state output can already say running after an
   automatic stop. The deployment SHA stays fixed to avoid retagging.
3. **Once enabled**, choose **apply** in a new dispatch within 15 minutes.
   Enter the reviewed plan's numeric GitHub run ID and `gptclaw-dev-host`.
   Approve the environment when required. Only this reviewed HCP saved run
   can be confirmed. Do not apply it in the HCP UI. Replan if main or state
   changed, a newer plan exists, or the review window expired.
4. Wait for the HCP result. A queued request is still pending. On interruption
   or timeout, inspect that run before any new operation. Never force-unlock
   or submit a second apply to resolve uncertainty. Record only sanitized
   results and links. Verify the retained host, active stop timer, strict
   private SSH and selected-device boot from forge-dev. Preserve the disk
   if the emulator is unavailable.
5. When everyone has finished, use the [tested stop](#provision-and-startstop)
   with `stopped` and `none`. The start shortcut cannot stop a session.

The provider also reports the separately managed project disk under
`aws_instance.dev_host.ebs_block_device`. A **verified tag-only refresh**
means the host's copy passed the [volume and attachment checks](../docs/053-android-runner-start/technical-design.md#separate-project-volume-observation).
Confirm that the HCP plan proposes no host, disk, attachment or tag edits.
If a device field or an unverified tag map blocks the plan, keep the
runner on the tested path and investigate the reported field.

If the summary reports **Unexpected resource drift**, open its HCP run link.
Compare observed changes outside Terraform with the proposed actions. A
refresh can detect changes even when the displayed plan proposes only one
update. Share only public resource addresses and field names for diagnosis.
Keep values, IDs and plan files private. Never confirm a refused run.
After resolving the cause, dispatch a new plan from current `main`.

If deployment files changed, the plan is mixed, an identity differs, or HCP
cannot prove scope, investigate before using the normal tested workflow.
Never relax destruction guards or add permissions to force a start. For
rollback, stop new dispatches, reconcile outstanding runs, discard unconfirmed
plans through reviewed controls and revert the scoped changes by PR once
jobs drain. Reverting code does not stop an instance.

## Provision and start/stop

The full quality job runs before every plan and apply on this route, even
for `running` and `none`. The default `stopped` can end an active session.
If another start intervened since plan review, obtain a fresh tested plan.
A state change during apply checks blocks submission.

After review/merge, open the [Terraform development host workflow](https://github.com/danielbardsley/gptclaw/actions/workflows/terraform-dev-host.yml).
Run on **main**, operation **plan**, Android runner state **running**. Inspect
the HCP plan: for initial provisioning only, expected additions are `aws_instance.android_runner`
and `aws_ec2_instance_state.android_runner`, cloud-init/output changes and ordinary
revision tags. For an existing runner start/stop, require a retained instance and
disk with only the intended state change and reviewed incidental updates. Reject
unexpected existing-host replacement, project-volume resize/detach/destruction,
ingress or IAM expansion. Then dispatch **apply**,
state **running**, confirmation **gptclaw-dev-host**, with existing environment
approvals. Retain the revision and GitHub/HCP links. Never apply locally.

For ordinary starts and stops, select **none** for key rotation on both the
plan and the apply. Use **running** to start and **stopped** to finish.
Default dispatch state is **stopped**, including unrelated future applies. A
four-hour boot timer stops Android and shuts down the runner, allowing up to 90
seconds for graceful exit. The encrypted disk survives stop/start; storage and
applicable IPv4/network charges remain. The timer is not a hard billing cap.

## Restart plan refuses destruction

The November 1 [restart plan](https://github.com/danielbardsley/gptclaw/actions/runs/41313415827)
used `main` revision `7b5fe51` and state `running`. Quality checks passed, but the
remote plan refused an Android-instance destruction because its guard is active.
No apply ran. Do not disable the guard or rerun an earlier unguarded revision.

The scoped source correction ignores observed public-IP association drift on the
runner, retaining its creation setting and all destruction/storage/access guards.
The pinned provider derives that ForceNew field from a current association, which
can be absent during a normal stop. This is a likely cause, not a verified live
attribute reading: the host role was denied read-only `DescribeInstances` and no
permission was expanded. The correction merged as `07e66ab` in PR #114. Use a
fresh plan on current main. Require no runner replacement/deletion or unrelated mutation
before apply. Actual retained-disk restart remains pending until that succeeds.

## First-boot SSH runtime-directory failure

The October 31 apply created runner `i-00eecaeb4e941cf5e`, but cloud-init
stopped at `sshd -t` with `Missing privilege separation directory: /run/sshd`.
KVM existed; Tailscale had not been installed and Android had not started.
The bootstrap now explicitly creates the root-owned 0755 runtime directory
before validating SSH, including on images using socket activation.

Updating ignored cloud-init source does **not** repair an existing instance.
The owner subsequently requested automatic machine setup instead of the proposed
manual SSM repair. Do not run the earlier two commands; that recovery path has
been superseded. No successful manual repair has been observed.

### Recovery completed; exception retired

The project owner approved one pipeline replacement of the failed instance and
its own fresh root disk, followed by restoration of its lifecycle guards. The
[reviewed plan](https://github.com/danielbardsley/gptclaw/actions/runs/41218238098)
and [apply](https://github.com/danielbardsley/gptclaw/actions/runs/41223764115)
used revision `379fc9f` and state **running**. HCP apply:
[run-WBWyfSrF2cVmyEsc](https://app.terraform.io/app/Bardsley/gptclaw-dev-host/runs/run-WBWyfSrF2cVmyEsc).
The apply added/replaced only the Android instance/state resources, destroyed
the failed runner `i-00eecaeb4e941cf5e`, and updated 14 revision tags.
Replacement: `i-0128be3340461d289`.

The one-replacement exception is now expired. This follow-up restores
`prevent_destroy = true` and `ignore_changes = [ami, user_data_base64]` and removes
`create_before_destroy`; merge it before any subsequent infrastructure apply.
No further replacement or manual SSM repair is authorized by this record. Do not
rerun the earlier manual repair proposal. The existing host/project-volume
protections and IAM/networking were preserved.

Live private SSH as forge verified KVM read/write access, active Android service,
`sys.boot_completed=1`, loopback emulator/ADB listeners and the four-hour stop
timer. An actual launcher screenshot was captured locally. Fresh SSH host trust
was established on first use through the newly enrolled private tailnet node;
subsequent connections require that saved host key. Android app and physical
device acceptance are separate from these runner observations.

## Rotate the dedicated key on the retained runner

This is an operator procedure. A protected apply prepares a handoff for the
existing `forge` account. It cannot log into the runner. The operator carries
the approved inputs to the private host using a trusted desktop session for
staging and a verified new-key session for retirement. No IAM, SSM command,
ingress, instance replacement or bootstrap replay is needed. The handoff is
public integrity metadata, not a secret or proof of authorization. Use only
the matching successful apply. A plan, stale output or restart is insufficient.

### Prepare and start

1. On forge-dev keep `id_ed25519`, `id_ed25519.pub` and `known_hosts` in
   `/home/forge/.ssh/forge-android-01/`, owned by forge, directory 0700,
   private key and trust file 0600. This survives project recreation. Root
   volume replacement requires recovery. Never copy the private key to the
   runner, a repository or an artifact.
2. Review [the public key](../infra/dev-host/android-runner.pub) and
   [installer](../infra/dev-host/lib/rotate_android_key.py) together. For
   each rotation pin `PREVIOUS` to the outgoing public key's SHA256 fingerprint
   before replacing the public file. Check the incoming public fingerprint
   against the local `.pub` using `ssh-keygen -lf`. Cloud-init uses this public
   file for new instances only. Keep both lifecycle guards in place.
3. After checks and merge, follow [the protected procedure](#provision-and-startstop)
   on current main for both **plan** and **apply**, with state **running** and
   key rotation **stage**. Expect the retained instance, disk, revision tags,
   requested state and handoff output. Confirm the exact instance ID and private
   node. Retain the HCP and GitHub run links. The six fields of the successful
   `android_key_rotation` output are phase, instance ID, Git SHA, installer
   SHA256, public file SHA256 and SHA256 of the desktop public key's base64 field.
4. On the desktop use the original desktop identity, with saved host trust.
   If missing, first verify the runner's host fingerprint independently through
   approved read-only operator access to that instance. Stop on a mismatch.
   Keep the working recovery session open until a fresh login succeeds.

```powershell
ssh -o StrictHostKeyChecking=yes -o IdentitiesOnly=yes -i "$env:USERPROFILE\.ssh\id_ed25519_forge_dev" forge@forge-android-01
```

In that trusted runner session, confirm `id -un` is `forge`, check
`cat /var/lib/cloud/data/instance-id` against the apply, and record the host
fingerprint from `ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`.
This host fingerprint differs from the client fingerprint.

### Apply the reviewed account change

In Bash on the runner as forge, substitute the six space-separated fields
from the successful apply (without surrounding Terraform quotes). Check the
phase before use. The subshell downloads only the reviewed installer and
public file, verifies both **before** execution and removes its own copies.

```bash
(
  set -euo pipefail
  umask 077
  read -r phase instance revision script_hash public_hash desktop_hash <<< 'PASTE_SIX_FIELDS_HERE'
  [[ $phase == stage || $phase == retire ]]
  [[ $revision =~ ^[0-9a-f]{40}$ ]]
  [[ $script_hash =~ ^[0-9a-f]{64}$ && $public_hash =~ ^[0-9a-f]{64}$ ]]
  tmp=$(mktemp -d)
  trap 'rm -f "$tmp/rotate_android_key.py" "$tmp/android-runner.pub"; rmdir "$tmp"' EXIT
  cd "$tmp"
  base="https://raw.githubusercontent.com/danielbardsley/gptclaw/$revision/infra/dev-host"
  curl -fsS --max-time 30 "$base/lib/rotate_android_key.py" -o rotate_android_key.py
  curl -fsS --max-time 30 "$base/android-runner.pub" -o android-runner.pub
  printf '%s  %s\n' "$script_hash" rotate_android_key.py "$public_hash" android-runner.pub | sha256sum -c -
  python3 -I rotate_android_key.py "$phase" "$instance" "$revision" "$script_hash" "$public_hash" "$desktop_hash"
)
```

Staging adds one entry atomically, preserving the old key, desktop key and
unrelated entries. Unexpected key formats or missing recovery access require
review. On failure keep the desktop session, resolve the discrepancy and repeat
the same phase. A retry cannot restore a retired key.

### Verify trust, test and retire

On forge-dev, with the verified runner name, compare the offered Ed25519
host fingerprint with the independent value above. For first enrollment only,
enter that exact SHA256 fingerprint at the OpenSSH prompt. Never accept a
different key or overwrite an existing mismatch. Use the same name every time.

```bash
access=/home/forge/.ssh/forge-android-01
runner_ssh=(ssh -F /dev/null -o ConnectTimeout=10 -o IdentitiesOnly=yes
  -o HostKeyAlgorithms=ssh-ed25519 -o "UserKnownHostsFile=$access/known_hosts"
  -i "$access/id_ed25519")
umask 077
"${runner_ssh[@]}" -o StrictHostKeyChecking=ask forge@forge-android-01 'hostname; id -un; cat /var/lib/cloud/data/instance-id'
"${runner_ssh[@]}" -o StrictHostKeyChecking=yes forge@forge-android-01 'hostname; id -un; cat /var/lib/cloud/data/instance-id'
```

Both logins must identify `forge-android-01`, `forge` and the applied instance.
If verification fails, leave the old key in place. Preserve the recovery session
and disk for diagnosis. For rollback before retirement use a reviewed change
removing only the staged fingerprint, then reconcile the public file through
review. A Git revert alone does not update the account.

Only after successful verification, repeat the protected plan and apply with
**running** and **retire**. Require the same instance and reviewed keys.
From forge-dev open a fresh `"${runner_ssh[@]}" -o StrictHostKeyChecking=yes forge@forge-android-01`
session and repeat [the account step](#apply-the-reviewed-account-change)
using the new **retire** output. It removes only the pinned prior fingerprint,
requires the replacement and desktop keys and tolerates a completed retry.
Recheck both logins before closing recovery access. Record sanitized results,
then use the protected workflow with **stopped** and rotation **none** when done.
If interrupted by automatic shutdown, use a fresh reviewed start and recheck
identity before resuming. Never reauthorize a missing private key for rollback.

## Connect and verify

Bootstrap downloads approximately 2.3 GB of pinned Android archives. Terraform
success does not establish bootstrap, tailnet enrollment or Android readiness.
Confirm the fresh `forge-android-01` node/tag and verified SSH host fingerprint.
If bootstrap fails, use reviewed SSM/operator diagnosis; never open public ingress
or grant forge sudo. The owner accepted Android SDK terms for this runner on
October 30, 2026; bootstrap records `/home/forge/android/license-accepted`.

On forge-dev, run these blocks in the same Bash terminal as `forge`. The
dedicated identity and saved Ed25519 host trust live outside every checkout.
Check metadata only. Never copy the desktop key or the runner key into a project.

```bash
access=/home/forge/.ssh/forge-android-01
stat -c '%U %a %n' "$access" "$access/id_ed25519" "$access/known_hosts"
ss -H -ltn 'sport = :15555'
```

Expect owner `forge`, directory mode 0700, both files mode 0600 and no listener
on port 15555. If a listener exists, verify it belongs to this session before
reusing it. Leave other sessions alone. For a new tunnel, verify the target first.

```bash
runner_ssh=(ssh -F /dev/null -o BatchMode=yes -o ConnectTimeout=10
  -o IdentitiesOnly=yes -o IdentityAgent=none -i "$access/id_ed25519"
  -o HostKeyAlgorithms=ssh-ed25519 -o StrictHostKeyChecking=yes
  -o "UserKnownHostsFile=$access/known_hosts")
"${runner_ssh[@]}" forge@forge-android-01 'hostname; id -un; cat /var/lib/cloud/data/instance-id'
```

Require `forge-android-01`, `forge` and the instance ID from the latest
protected apply. Stop on missing files, failed authentication, a host key
warning or an identity mismatch. Use the
[reviewed recovery procedure](#rotate-the-dedicated-key-on-the-retained-runner)
before retrying. Never bypass host verification or regenerate the key as a workaround.

With the port free, start this loopback tunnel and leave it in the foreground.

```bash
"${runner_ssh[@]}" -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
  -L 127.0.0.1:15555:127.0.0.1:5555 forge@forge-android-01
```

In another forge-dev terminal, verify the approved pinned platform-tools
executable is on PATH. Connect to this tunnel and check the exact serial.

```sh
timeout 15s adb connect 127.0.0.1:15555
timeout 10s adb devices -l
timeout 10s adb -s 127.0.0.1:15555 shell getprop sys.boot_completed
```

Require serial `127.0.0.1:15555` in state `device` and boot result `1`. Use
`-s 127.0.0.1:15555` for every device operation. Stop on ambiguous, offline
or unauthorized devices. Inspect a launcher screenshot and exercise input.
As forge on the runner, verify that `/dev/kvm` is readable and writable,
`emulator -accel-check` succeeds, `systemctl list-timers gptclaw-android-stop.timer`
shows the stop timer and `ss -ltn` shows only loopback emulator/ADB listeners.

For the earlier walk application only, the recorded target used private API/issuer
ports 8443/8444 on the development host and the synthetic journey
sign-in → walk → stops/notes → End → Save → History/reopen. Reconfirm its current
contract before reuse. For the new monorepo, select its product journey and approved
private API binding first; do not inherit the old ports, APK or acceptance claims.
Do not capture credentials, inbox action links or real private locations.
Emulated GPS does not establish physical-device recording/battery acceptance.

Disconnect only the session-owned serial with
`timeout 10s adb disconnect 127.0.0.1:15555`, then press Ctrl+C in the
tunnel terminal. Once all sessions are finished,
[stop the runner](#provision-and-startstop) and verify the protected apply.
Preserve the disk on failure. Removal/replacement requires a reviewed change to
its destruction guard. Keep the confirmed dedicated private key in its reviewed
private storage; retiring the public key in source alone does not revoke an already provisioned
authorized_keys entry. Source rollback likewise does not roll back disk data.

## Guidance inherited by projects

New planning and application projects receive the portable
[Android testing guide](../templates/projects/engineering/android-emulator.md)
through engineering bundle 1.2.0. Mobile standards link to it; it covers ordinary
project testing, not provisioning or recovery. Existing projects need an explicit
reviewed adoption. Allocate a shared-emulator slot and approved access per project;
use only the dedicated host identity and verified trust approved for that session.
