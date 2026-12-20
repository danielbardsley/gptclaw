# Controlled receipt pilot

A tester signs in, submits a synthetic request and receives one link to an
account-protected record. After a fresh sign-in, only the original account can
read the subject. Use this standalone example to rehearse the launch pattern
in a reviewed product repository. Keep existing private previews and released
starters unchanged. No AWS resources, credentials or approved recipients ship
with this example.

## Reproduce the isolated journey

From this directory run `./verify.sh podman` locally or `./verify.sh docker` in
isolated CI. Both use Bash, Python 3 and the selected container engine. Setup
fetches digest-pinned images, hash-locked wheels and a pinned browser package.
The audit contacts the advisory service. A separate disposable PostgreSQL 18
container has no external network and no published ports. The browser and API
share its loopback. Fresh random test credentials live only in a private
temporary fixture. The script removes its own fixtures on exit.

The check uses Chromium at phone width with keyboard activation. It signs in,
submits, confirms capture, signs out, reopens the saved URL, and checks another
account's denial. API tests read the captured message independently and
exercise an injected SES and SQS client. No internet-facing browser session,
RDS deployment, real email, native client or owner acceptance is implied.
The staging milestone still requires an independent inbox observer and
an off-tailnet browser following the actual delivered link.

## Image and service contract

Build from this directory with [Dockerfile](Dockerfile) in the reviewed build
workflow. Promote its attested image digest unchanged. The image runs as UID
10001 with a read-only filesystem. The normal command is `serve`. Only the
Terraform-declared one-shot task may use `migrate` or `rotate`. Never pass
secret values as arguments, in a repository file, or through a development
session. Restrict network access to trusted ingress and the reviewed database
and service endpoints.

| Binding | Meaning |
|---|---|
| `PILOT_ENV`, `PILOT_ORIGIN` | Development allows only HTTP loopback and capture. Staging and production require one exact HTTPS origin. Terminate TLS at the protected load balancer. |
| `PILOT_RELEASE` | Immutable image digest including the `sha256:` prefix. Healthy `GET /ready` returns it in `X-Release-Digest`. Independently compare the deployed ECS digest with that claim. `GET /health` indicates liveness only. Keep both probe routes restricted. |
| `PILOT_DB_HOST`, `PILOT_DB_NAME`, `PILOT_DB_USER`, `PILOT_DB_PASSWORD` | Private RDS endpoint on 5432, dedicated database, scoped login and injected Secrets Manager credential. TLS verifies the hostname and pinned RDS trust bundle. Review bundle updates and rebuild before expiry. |
| `PILOT_USERS` | One injected secret containing a JSON object keyed by stable account ID. Each value has `email` and `token_sha256`. Use 2–10 distinct controlled accounts. Issue each tester an independent random 32-byte token encoded as unpadded base64url. Store the lowercase SHA-256 hex digest of the **encoded** token. Never reuse account identifiers or accept human passwords. |
| `PILOT_MAIL` | `capture` for development with reserved .invalid addresses only, `off` for closed tasks, `restricted` for controlled trials, `live` only in production. The pilot always limits sending to the configured accounts, including live mode. |
| `PILOT_SENDER`, `PILOT_SES_CONFIG`, `PILOT_FEEDBACK_QUEUE`, `AWS_REGION` | Verified no-reply address, scoped configuration set, regional SQS URL and task region. Only the active task role receives SES and feedback permissions. |

Forward the exact public Host, Origin, session cookie and allowed methods on
both regional and CloudFront routes. Disable shared caching. The web paths
are `/`, `/app.js`, `/app.css` and `/requests/{id}`. The browser uses same-origin
JSON only. Sign-in and sign-out use POST and DELETE on `/api/v1/session`.
A successful sign-in sets a host-only, Secure, HttpOnly, SameSite=Strict
cookie for 15 minutes outside development. No credentials appear in links.
POST `/api/v1/requests` with a fresh UUIDv4 `id` and a 1–160 character
`subject`. Retain the ID for retries. GET `/api/v1/requests/{id}` checks the
session and ownership again. [OpenAPI](tests/openapi.json) tracks the exact
generated contract offline. The application exposes no public documentation,
inbox, feedback webhook, reset, debug or administration route.

### Delivery and containment

The address comes only from the authenticated account. The pilot caps new
submissions at ten per recipient in a rolling 24 hours and admits up to 120
non-probe requests per process per minute. Review aggregate ingress and sender
limits before rehearsal. A request and durable delivery reservation commit
together. In development the database also stores the rendered capture in
the same transaction. Restricted delivery drains up to three short feedback
polls before a new reservation. An unprocessed backlog or failed poll stops
that attempt. Permit only the owned SES configuration set through the scoped
SNS topic into the private raw-event queue. Duplicate bounce and complaint
events suppress by recipient fingerprint before acknowledgement. Check queue
age, dead letters, sender reputation, suppression and alarms independently.

The sender makes one bounded SDK attempt per reservation. Replaying a request
returns its status without a second send. Reconcile `reserved` and `unknown`
outcomes with provider evidence before any new action. Treat `accepted` as
provider acknowledgment only. Stop sends by applying the reviewed closed-mail
configuration and removing role permission. Drain and verify the previous tasks.
There is no queued test replay. Already submitted messages cannot be recalled.
This outbound-only pilot has no reply mailbox or receiving provider. A product
that needs either must first provision it through the reviewed pipeline and
prove routing, validation, deduplication and retention separately.

### Database jobs

1. Bind the migration task to the reviewed image and exact SHA-256 hex digest
   of [migration.sql](src/pilot/migration.sql) in `PILOT_MIGRATION_ID`. Use the
   service-managed master credential only in this job. Inject distinct
   `PILOT_RUNTIME_USER` and `PILOT_MIGRATOR_USER` logins with their corresponding
   `_PASSWORD` secrets and set `PILOT_SECRET_GENERATION`. The application
   receives only the runtime login. Never copy development dumps or roles.
2. For first use set prior `PILOT_SCHEMA` to 0. The task checks an empty
   dedicated database, bootstraps the scoped roles and applies the schema as
   the migrator. An existing compatible v1 ledger uses prior 1 for the additive
   change. Both paths yield revision 2. Existing data changes require a
   target-prefixed `PILOT_BACKUP_ID` and `PILOT_BACKUP_VERIFIED_AT` Unix time
   no older than 24 hours. The task checks binding and age. The operator
   separately verifies the actual restore trial, contents and recovery budget.
3. For rotation, close traffic and mail and drain connections first. Select
   `rotate`, prior 2 and exactly the next generation. Inject the previous
   runtime and migrator values from AWSPREVIOUS as
   `PILOT_PREVIOUS_RUNTIME_PASSWORD` and `PILOT_PREVIOUS_MIGRATOR_PASSWORD`.
   The job serializes with migrations, verifies both prior connections, changes
   both roles transactionally, requires rejection of stale credentials and
   reconnects with both new identities. Recreate tasks before reopening.
4. An interrupted change leaves a blocking receipt or occupied target.
   Reconcile the exact job, schema, credential generation and current writes.
   Keep traffic and sending closed. Preserve records and backups. Use an
   approved compatible forward repair or restore to a separate target.
   Never reset the database, rerun a job blindly or assume a code rollback
   undoes a schema change. Confirm read/write behavior, member isolation,
   previous client compatibility and recovery time and data loss before switch.

## Quality and adoption decisions

The project owner reviews the following adaptations before a live trial.
This compact Python and plain JavaScript example owns its own checks. It
does not inherit a generated project's private route prefix, demo endpoints,
Next.js toolchain or private smoke adapter.

| Gate | Local and CI evidence | Still required for a product |
|---|---|---|
| Dependencies and build | Digest-pinned Python 3.13 and uv, exact [lock](uv.lock), wheel-only install, Bandit, pip-audit and image build | Required CI result, provenance, image scan, advisory triage and dependency updates |
| Code and compatibility | Black, isort, Ruff, strict mypy, pytest, separate 80% statement and branch floors, OpenAPI snapshot and PostgreSQL migration tests | Previous deployed client, exact RDS 16/17 target version and RDS role/schema restrictions, managed backup and isolated point-in-time restore |
| User experience | Narrow Chromium journey, keyboard submission and typed DOM text | Production identity provider, consent and account lifecycle, full accessibility audit, JS lint, capacity and latency budgets |
| Service behavior | Denied origins, wrong users, role separation, stale logins, message replay and mocked feedback | Public DNS/TLS, origin denial, real sender authentication, feedback and delivery, rotation, alerting and withdrawal |

Keep the example isolated from customer data. To serve more than a controlled
pilot, replace test-token sign-in with the reviewed product identity provider,
establish durable account ownership and recovery, and design background
delivery and continuous feedback processing for the measured traffic.
Issue fresh acceptance evidence after those changes.
