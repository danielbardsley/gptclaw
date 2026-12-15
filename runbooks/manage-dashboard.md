# Operate the private projects dashboard

The dashboard is platform tooling from [SPEC-027](../docs/027-dashboard-project-inventory/spec.md),
[SPEC-028](../docs/028-dashboard-live-service-status/spec.md) and
[SPEC-029](../docs/029-dashboard-project-links/spec.md). Source is reviewed in
`platform/dashboard/`; installed assets live separately on the project volume under
`/srv/forge/platform`. Operate as forge through `scripts/manage_dashboard.py` using
the prepared isolated manifest interpreter. This does not manage project data.

## Build and prepare

The approved base directory must already exist with forge ownership and mode 0700.
The existing project-volume mount root is owned by root; forge does not create or
change permissions on it. If `/srv/forge/platform` is absent, the existing operator
must provision only this new application directory after reviewing this runbook:

```sh
test ! -e /srv/forge/platform && test ! -L /srv/forge/platform && sudo install -d -m 0700 -o forge -g forge /srv/forge/platform
```

First verify the expected project volume is mounted at `/srv/forge`. If the path exists
with unexpected ownership, links or contents, inspect it rather than overwrite it.
This is scoped operational allocation on the existing protected project volume: it
changes no AWS resource, mount, identity, deletion protection or host access control.
No forge privilege or parent-directory permission change is granted. Preserve the
existing reviewed operator path and infrastructure gates; do not run unrestricted
sudo or use an AWS configuration workaround.

Use the reviewed Node/pnpm profile in [the toolchain registry](../config/toolchains/v1.json),
with the immutable `templates/apps/node-toolchain` recipe if the matching image is
not already installed. Do not install host Node, pnpm or Python packages.

Inside the reviewed rootless container, mount only `platform/dashboard` at `/workspace`,
use `/workspace` as working directory, set `NEXT_TELEMETRY_DISABLED=1`, finite CPU,
memory/PID limits, and run:

```sh
pnpm install --frozen-lockfile --ignore-scripts --no-runtime --pm-on-fail=error --ignore-pnpmfile --registry=https://registry.npmjs.org/
pnpm test
pnpm typecheck
pnpm build
```

The build creates standalone Node assets and static files in ignored `.next/` output.
Keep caches/build files on the project volume; the host root volume is capacity-limited.
No starter demo UI, demo API or application database is included. The two API reads
are `/dashboard/api/health/` and `/dashboard/api/snapshot/`.

```sh
/srv/forge/projects/gptclaw/.venv-manifest/bin/python -B scripts/manage_dashboard.py prepare
```

Preparation validates the standalone assets, records their hashes, freezes the exact
local image ID and provider snapshot/interpreter, and creates an immutable release in
`/srv/forge/platform/releases/<sha256>/`. The `run/` socket directory is mode 0700.
Unknown existing files/unsafe ownership/symlinks are refused, and failed owned stages
are retained for inspection. Project manifests, data and existing routes are untouched.

## Install and start the owned services

After review and relevant checks, use the prepared release identity:

```sh
/srv/forge/projects/gptclaw/.venv-manifest/bin/python -B scripts/manage_dashboard.py start --release <sha256>
/srv/forge/projects/gptclaw/.venv-manifest/bin/python -B scripts/manage_dashboard.py status
```

This serializes dashboard operations and owns only:

- `~/.config/systemd/user/gptclaw-dashboard-collector.service`
- `~/.config/containers/systemd/gptclaw-dashboard.container`
- `/srv/forge/platform/owner.json`, immutable releases and the owned socket namespace

The collector runs as forge from a versioned provider snapshot, using the prepared
Python environment. The frontend uses a rootless container publishing only
`127.0.0.1:18200:3000`. Its only host mounts are immutable frontend assets and the
read-only collector socket directory. It receives no project/runtime credential
store or Podman socket. Both services have finite resource limits and restart policy.
Unknown/drifted units or systemd drop-ins block lifecycle changes. Keep the prepared
Python environment while the collector depends on it.

Collector observations and transitions are in memory. Socket lifecycle receipts
record only an inode/device pair; a restart may replace a socket only after proving
its exact owned stale inode under an exclusive lock. An unknown or live socket is
preserved for inspection. This is accidental-exposure protection within the shared
forge account, not isolation from malicious code running as the same user.

## Private Serve route: operator step

Forge does not receive Tailscale administration or new sudo rights. Inspect the
existing Serve configuration through the established operator path. Require that
`/dashboard/` is absent or already targets this exact backend, preserve `/projects/`
and every unrelated handler, and require Funnel off. First prove the frontend is
healthy locally, sending the configured tailnet Host header:

```sh
curl --fail --header 'Host: <forge-dev-tailnet-host>' http://127.0.0.1:18200/dashboard/api/health/
```

Only the existing authorized operator configures the reviewed owned path:

```sh
sudo tailscale serve --bg --https=443 --set-path=/dashboard/ http://127.0.0.1:18200/dashboard/
```

This runbook supplies a scoped procedure, not a new permission grant. Keep the existing
operator/infrastructure gates. Do not reset Serve, change EC2 configuration directly,
broaden permissions after denial or enable Funnel. Capture sanitized configuration
and HTTPS/browser evidence. The dashboard URL is
`https://<forge-dev-tailnet-host>/dashboard/`; it is useful only from the tailnet.

The frontend checks the configured Host/Origin, browser fetch site, request path and
read method. Arbitrary root paths, URL overrides, mutation methods and cross-origin
reads are rejected. A successful loopback probe does not establish owner desktop
access; that requires the owner's tailnet browser acceptance.

## Inventory metadata and freshness

Optional `metadata.json` is maintained through reviewed operator edits, never through
a dashboard write endpoint. Use forge ownership, mode 0600 and this versioned shape:

```json
{"schema_version":1,"projects":[{"root":"/srv/forge/projects/example","id":"example","owner":"Project owner","repository":"https://github.com/example/project"}]}
```

Bind entries to the exact canonical root and validated ID. Use only non-secret labels
and canonical credential-free HTTPS GitHub URLs. Missing data shows “Not recorded”;
invalid registries cannot replace project identity. Do not populate metadata by reading
Git credential/configuration or broker secret stores. The registry is bounded to 256
entries/128 KiB. The scan is bounded to 256 candidates across all levels, 4096 entries,
10 seconds and a 1 MiB public response. Discovery does not execute repository code.
Snapshots refresh at 30 seconds and become stale after 60 seconds without success.
README/index labels in expanded project details check safe file presence only, not
prose quality. The overview has no Docs column.

### Monorepo inventory

A validated top-level application can contain additional projects with their own
`.gptclaw/project.yaml` directly below it or under `apps/`, `services/` or
`packages/`. A workspace directory with its own manifest is itself a member.
Discovery skips declared components, managed worktrees, hidden directories and
common dependency/build directories. There is no unrestricted recursive search.

One dashboard row shows each application. Expand it for each member's ID,
relative path and separate observations. A ready API does not establish mobile
readiness. The project count refers to top-level applications. The snapshot
keeps individual rows joined by `parent_key`. Lifecycle controls target only
the top-level manifest and its declared components. Duplicate IDs across any
level suppress the conflicting bindings. A partial scan can retain stale rows.
If the mobile policy check fails, the provider cannot attest the project against
its recorded release. Review its protected SDK, advisory and toolchain inputs
before using Metro. The dashboard withholds the session and Expo Go launch.
A missing repository label requires an exact registry entry as described above.

If inventory reports `version` diagnostics after adding a supported project type,
compare the installed release's frozen provider with current reviewed schema support.
An older installed validator can omit newer valid projects even when current source
validates them. Prepare a current provider release and follow the controls/provider
alignment procedure below before activation. Retain actual validation warnings;
do not remove project manifests or suppress diagnostics to make inventory complete.

## Stop, rollback and recovery

```sh
/srv/forge/projects/gptclaw/.venv-manifest/bin/python -B scripts/manage_dashboard.py stop
/srv/forge/projects/gptclaw/.venv-manifest/bin/python -B scripts/manage_dashboard.py rollback
```

Stop only the two owned services. Rollback selects the recorded previous immutable
release and verifies assets/unit ownership before activation; it never modifies project
runtimes, sources, metadata, databases or public previews. Preserve releases and registry
for recovery. If an interrupted installation leaves unknown unit/receipt state, inspect
it through review rather than overwrite it. To remove the private dashboard route, the
operator must first verify that its current target matches the owned backend; remove
only that handler and preserve all others. Never reset Serve or delete project data.

## Enable the reviewed status and links increments

The default release enables inventory only. After its foundation is verified, prepare
and activate the reviewed status increment with `--with-status`; enable the link
increment with `--with-links` (which also enables status). Exact feature flags are
frozen in the release descriptor and included in its identity. The collector exports
a fixed full snapshot; browser reads never spawn project observations.

Provider 1.9.0 adds `gptclawctl observe --project-root <owned-root>` with observation
and route schema 1. It remains read-only: ownership/readiness checks precede metadata
projection, native calls are allowlisted, receipt writes are refused and no snapshot
publication occurs from observation. Clean preloaded forkserver workers collect at
most four projects concurrently, bounded by available CPUs, with at most three component-read threads per group
and a four-second project deadline. Twenty projects form a bounded collection window;
larger inventories rotate windows and show capacity/freshness limitations. Status
becomes stale after 30 seconds; first-observed and change-detected labels do not
promise exact unseen event times. Uptime/counters describe the current instance.

Private app/docs links require fresh ready publication and exact observed route
capability. The provider verifies only fixed owned docs paths with a bounded private
GET; the pure link layer never crawls URLs. Repository links use validated metadata
and the browser's GitHub authentication. Log-viewer/preview-registry adapters remain
unavailable until their separately accepted prerequisites exist. No logs endpoint,
Funnel operation or public preview is added by these feature switches.

## Typed lifecycle controls (SPEC-037)

Provider 1.15.0 and dashboard control schema 1 add typed project Start/Stop/Restart/
Rebuild/Pause/Resume and selected component Restart. Prepare a reviewed immutable
release with `--with-controls` (implies live status); controls remain off in releases
prepared without that explicit flag. `--with-links` remains independent. A controls
release owns the additional `gptclaw-dashboard-control.service` and `/run/gptclaw/control.sock`
in the existing private socket namespace. The frontend receives no source directories,
credential store or Podman socket. Installing code is separate from actual acceptance.

Before activating controls, upgrade the stable CLI/ingress through the reviewed
provider path using the same frozen provider as the prepared dashboard release.
Starting a specifically authorized disposable fixture through that provider runs
the existing owned `ensure_ingress` installer: it replaces only the verified launcher
and owned ingress unit and briefly restarts the shared loopback router. Preserve
all Serve handlers and project processes. The controls installer refuses activation
if the stable launcher and ingress ownership receipt do not reference that exact
provider. A read-only dashboard release remains usable with the older provider.
Do not manually retarget the symlink or edit the ownership receipt to pass this gate.

The write population is the existing dashboard tailnet population. There are no new
individual user accounts/roles. Capability preflights have a twelve-second isolated
worker deadline. Two background readers publish each completed project immediately;
the next bounded collection begins after a fifteen-second rest. Discovery remains
bounded by the inventory contract. Exact Host/Origin, same-origin Fetch Metadata, JSON,
a Secure/HttpOnly/SameSite session cookie, CSRF proof and a 60-second typed intent
bind browser consent to the selected action, component and source/runtime generation.
Controls-enabled collector units also use two isolated status readers with an
eight-second deadline, so observation and control reads share this two-CPU host.
Read-only releases retain their existing status budget; health freshness stays
unchanged in both modes.
The browser cannot specify paths, unit/container names, URLs, argv or environment.
Only explicit submissions mutate; snapshot/status/navigation/disclosure remain reads.

The controller limits outstanding intents to 64, sessions to 128 (15-minute expiry),
active operations to four globally and one per project. It keeps terminal results for
seven days, within 1000 records/10 MiB; active/unknown evidence is never auto-pruned.
A full safe-retention budget refuses new actions instead of discarding evidence.
Recent shows at most five results per project. This is operation evidence, not a
platform audit timeline. Status/links use real observations, not optimistic UI state.

Interrupting project actions and individual restarts require inline confirmation.
WEB/API/DB restarts leave sibling processes running. A database restart preserves the
same volume and credentials but can briefly fail dependent requests; failure to
reconnect requires a separate explicit API restart. Ephemeral API data can be lost.
Rebuild stages locked source/dependencies/builds separately, replaces generated outputs
only after stopping the selected application component, and retains displaced outputs
under the owned provider operation build directory. New rebuilds refuse when eight
retained build stages exist or less than 2 GiB remains available; inspect and retain
needed recovery outputs before any scoped cleanup. No automatic source/data deletion
is introduced. It never rebuilds PostgreSQL,
changes dependencies/locks or runs migrations; a stopped project stays stopped.

Pause/Resume is available only for stateless single-service and web/API groups.
Pause withdraws publication, freezes consumers before dependencies and retains the
instances. Resume unfreezes dependencies first and republishes only after readiness.
Stop also supports paused instances; Restart/Rebuild require Resume or Stop first.
Database groups and Metro cannot pause/resume; Metro cannot rebuild. Metro controls
retain explicit transport and the original absolute session expiry and never renew
or opt in. A bound backend remains separately controlled through its own project row.
Start on a running Metro session is a no-op, including its final minute; Stop remains
available then, while a replacement needs at least 60 seconds of the original lease.
Observation refreshes do not invalidate an intent's stable session identity. Success
requires fresh process/protocol/private-route readiness, not only a running phase.

All new provider mutations take the source/project locks plus a durable guard.
Native container freeze/unfreeze has a 30-second command deadline; service stop 90
seconds; application start 300 seconds; readiness 120 seconds. Isolated Node install/
build jobs have 600-second command deadlines; Python's reviewed installer retains
its existing bounded job deadline. These are stage deadlines, not claims that an
operation has no effects after timeout. Unknown native outcomes block new writes.

Before release change or rollback, disable submissions using the reviewed manager:

```sh
/srv/forge/projects/gptclaw/.venv-manifest/bin/python -B scripts/manage_dashboard.py disable-controls
```

This preserves status/results and running services. Wait for accepted/running actions
to finish; do not restart the controller to cancel one. If an action becomes unknown,
retain its operation ID and inspect managed status, owned receipts and unit state.
Use the reviewed provider's explicit inspection/reconciliation interface:

```sh
gptclawctl control capabilities --project-root <owned-root>
gptclawctl control reconcile --project-root <owned-root> --operation-id <opaque-id> --confirm <project-id>
```

Reconcile verifies the exact guard/target and observed resources under the project
lock; an owned live job or ambiguous ownership still refuses. It acknowledges partial
observed effects as failed and permits a new explicitly confirmed action, never replays
the previous one. Inspect a partially paused project and use explicit project Stop
when that is the intended recovery. Missing/drifted units, interrupted output swaps
or inconsistent native state need scoped operator inspection; do not remove unknown
files, clear receipts or reset a database to make reconciliation pass.

The manager refuses replacement/rollback while records remain active/unknown or
runtimes remain paused, preserving evidence and data. After reconciliation/resume,
restore a compatible reviewed immutable release through the existing manager.
Rollback changes the dashboard/controller only; do not stop project runtimes or
remove volumes/routes/source. The controls-disabled release preserves reads and
hides write capability when its provider/controller contract is unavailable.


Local native verification can use the optional `scripts/tests/check_controls_runtime.py`
harness with `--profile single` (API), `single-web`, `group`, `database` (API/DB)
or `database-web` (WEB/API/DB) in the prepared manifest
environment. It requires matching verified canonical toolchain metadata/images and
reverifies exact executable versions in an isolated namespace. Generated Quadlets
are translated by a test adapter into owned rootless containers; no actual host unit,
Serve handler, installed provider or existing project is changed. Its fixture tree,
operation receipts, loopback ports and synthetic database are task-owned. Successful
runs verify ownership before removing their containers/networks/image aliases and
fixture tree; failures retain source/receipts for inspection. These results supplement,
and do not replace, separately authorized real systemd/private/browser acceptance.

## Dashboard collection resource use

Snapshot requests renew a shared 15-second viewer lease in each reader service.
Without snapshot requests, inventory, status and control capability collection sleep;
health checks do not renew the lease. A visible dashboard polls every five seconds;
hidden tabs stop polling and refresh immediately when visible again. Existing clients
must reload once after upgrading to receive this browser behavior.

Opening the dashboard wakes background collection. Its first response may contain
unavailable or aged snapshots until reads complete; existing 60-second inventory and
30-second status/control freshness rules still apply. Requests coalesce and do not
run provider probes synchronously. While viewed, inventory runs every 30 seconds,
status and capability rounds each rest fifteen seconds after completion.
Deadlines, worker bounds, ownership checks and action-time generation validation remain
in force. Operation completion/recovery monitoring continues without viewers.

The schema meta-validation cache holds 16 exact schema byte strings, enough for the
supported versions with bounded headroom. Project manifests are still fully validated
on every read; changed schema bytes cannot reuse an earlier validation result.
See [CPU investigation and verification](../docs/037-dashboard-constrained-controls/performance.md).

The active resource profile targets status changes within 30 seconds under supported
load. It batches native reads for the selected window and rechecks exact trusted
catalogue bytes before reusing validation. The frontend still reads cached snapshots
every five seconds while visible; it cannot start probes per tab. Status retains its
30-second stale threshold and action checks remain immediate.

The collector owns up to eight fixed read-only PostgreSQL client sessions, tied to
verified container instances and credential epochs. Each uses the existing in-container
password file; no new credential file or host package is created. Queries have a
one-second deadline and server statement/lock timeouts. Sessions close on idle, failure,
replacement and shutdown. The thin collector runner is part of new immutable provider
snapshots; releases using older providers retain their original entrypoint for rollback.
