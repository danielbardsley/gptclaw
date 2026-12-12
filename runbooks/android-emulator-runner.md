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

The current DogStats scaffold is a source monorepo at `/srv/forge/projects/dogstats`
with `api/` and `mobile/`. Its Expo Go starter supplies JS exports, not an APK.
Managed backend binding currently requires separate canonical Git roots; the
monorepo has no reviewed activation/binding or native APK build contract yet.
Record these gaps before installation/journey claims, and continue independent
source work. Do not copy an old local binding, credential or unrelated APK to
make the new scaffold appear configured.

The local SSH key, host trust, platform-tools and APK paths from earlier DogStats
work are historical references. Confirm their existence and ownership without
reading key contents; the new scaffold does not recreate them. Missing access or
a host-key mismatch needs the reviewed operator path, not key regeneration,
`StrictHostKeyChecking=no`, public ingress or a replacement emulator.

Retain installed app data during upgrades. Exercise the selected approved product
journey and reopen its saved result; do not assume the old walk/notes journey is
the new scaffold's product specification. Keep bounded screenshots/logs private,
label emulator evidence, and report source, APK, install, journey and physical
qualification separately. Stop this runner through the protected workflow and
close only the session-owned tunnel when the test session ends. The four-hour
timer is a backstop, not completion evidence.

## Provision and start/stop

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

For later start/stop use that same plan/apply path with **running** or **stopped**.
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

## Connect and verify

Bootstrap downloads approximately 2.3 GB of pinned Android archives. Terraform
success does not establish bootstrap, tailnet enrollment or Android readiness.
Confirm the fresh `forge-android-01` node/tag and verified SSH host fingerprint.
If bootstrap fails, use reviewed SSM/operator diagnosis; never open public ingress
or grant forge sudo. The owner accepted Android SDK terms for this runner on
October 30, 2026; bootstrap records `/home/forge/android/license-accepted`.

From forge-dev, replace `/absolute/private/runner-key` with the confirmed existing
dedicated key path, then leave this tunnel running. Use the verified tailnet DNS
name if the short hostname is not resolved. Keep saved SSH host-key checks enabled:

```sh
ssh -N -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 \
  -i /absolute/private/runner-key \
  -L 127.0.0.1:15555:127.0.0.1:5555 forge@forge-android-01
```

Verify the existing pinned platform-tools executable on forge-dev, then use its
`adb connect 127.0.0.1:15555`;
always select serial `127.0.0.1:15555` for subsequent commands. Check `sys.boot_completed`
equals **1**, inspect a launcher screenshot and exercise input. As forge on the
runner, verify `/dev/kvm` is readable/writable, `emulator -accel-check` succeeds,
`systemctl list-timers gptclaw-android-stop.timer` shows the stop timer, and `ss -ltn`
shows only loopback emulator/ADB listeners. Confirm any authorization prompt
belongs to this dedicated emulator; don't control an unrelated phone.

For the earlier walk application only, the recorded target used private API/issuer
ports 8443/8444 on the development host and the synthetic journey
sign-in → walk → stops/notes → End → Save → History/reopen. Reconfirm its current
contract before reuse. For the new monorepo, select its product journey and approved
private API binding first; do not inherit the old ports, APK or acceptance claims.
Do not capture credentials, inbox action links or real private locations.
Emulated GPS does not establish physical-device recording/battery acceptance.

Stop only this runner through Terraform when finished; close its SSH tunnel.
Preserve the disk on failure. Removal/replacement requires a reviewed change to
its destruction guard. Keep the confirmed dedicated private key in its reviewed
private storage; retiring the public key in source alone does not revoke an already provisioned
authorized_keys entry. Source rollback likewise does not roll back disk data.
