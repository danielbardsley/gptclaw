# Design 056 · Shared production with independent releases

**Draft · 1 January 2027 · Project owner**

[Specification](spec.md) · [Costs](#monthly-aws-costs) · [Tasks](tasks.md) · [Acceptance](acceptance.md)

## Starting point

At GptClaw `fa04fed`, the [initial account record](../054-production-launch/acceptance.md#initial-account-on-hcp-terraform-free)
shows 14 administrative and two foundation additions. Trust, empty admission
and a budget exist. The temporary exception ended. Repeat plans, effective
denials, independent role evidence and budget delivery still need proof.
[Enrolment](../055-project-enrolment/acceptance.md) has offline evidence.
Its first two deployments concern a log group and a tag. No shared serving
stack, project launch or live recovery follows from either record.

The [v1 launch design](../054-production-launch/technical-design.md) shares
an account. Its [product root](../../templates/production/v1/product/README.md)
duplicates the network, ingress, cluster and RDS for a database-backed API.
The private DogStats SPEC-018, its design, tasks, acceptance and adapted
product root retain this layout. Its first public milestone is API persistence
with controlled synthetic users. Dev capture, public signup, media, mail
and mobile distribution have no role in the serving path.

## Serving topology

```mermaid
flowchart TB
    C[Internet clients] -->|HTTPS via project DNS| L
    subgraph V[Production VPC]
      L[One ALB across public subnets A and B · ACM SNI · shared WAF]
      L -->|Host A and allowed route| A[Target group A]
      L -->|Host B and allowed route| B[Target group B]
      subgraph E[One ECS cluster · independent Fargate services]
        A -->|HTTPS to private IP| X[Service A · one task · SG A]
        B -->|HTTPS to private IP| Y[Service B · one task · SG B]
      end
      X -->|TLS 5432| D1
      Y -->|TLS 5432| D2
      subgraph R[Private RDS PostgreSQL · one primary in A · subnet group A and B]
        D1[Database A · roles A]
        D2[Database B · roles B]
      end
      X -->|Outbound TLS| G[Internet gateway]
      Y -->|Outbound TLS| G
    end
    G --> S[Regional AWS APIs]
```

Use one non-overlapping regional CIDR. Two public subnets carry the ALB
and eligible tasks. Budget [at least /27 and eight free addresses per ALB subnet](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/application-load-balancers.html)
after peak task ENIs, with spare space for replacements. Disable automatic
public address assignment. Only these route tables have an internet gateway
default. Retain [two isolated DB subnets in separate AZs](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_VPC.WorkingWithRDSInstanceinaVPC.html)
with local routing only. No public DB address, IPv6 escape route, Dev peering
or public snapshot. Place the first task alongside the primary when practical.
Keep ALB cross-zone distribution enabled. An AZ loss can stop the service.
No standby task or database is purchased by creating a second subnet.

Use an independent, expiring rehearsal VPC and workspaces with their own
roles, names, secrets, logs, data, limits and closed-by-default routes.
Share only the approved immutable build through scoped pulls. Never connect
Dev to either target. Restrict rehearsals to synthetic data and approved
tester addresses. Keep live registrations, run evidence and operator details
in private records. Public requests carry only opaque IDs and fingerprints.

## Ownership and deployment authority

```mermaid
flowchart LR
    F[Reviewed GptClaw main] --> G[Foundation Actions]
    G --> H[Administrative and foundation HCP runs]
    H --> I[Shared AWS assets and project allocations]
    I -. scoped contract .-> P
    I -. scoped contract .-> Q
    A[Private A release] --> P[Actions A] --> U[HCP state A] --> X[Service A]
    B[Private B release] --> Q[Actions B] --> V[HCP state B] --> Y[Service B]
```

One writer per resource and attribute. Project ownership includes exclusive
use and control of the release. Resources that can affect another project
are provisioned on its behalf through the foundation. Releasing a new image
does not require changing a listener, rerunning a neighbour or rewriting
the registry.

| Writer and state | Owns | Excluded authority |
|---|---|---|
| Independent administration, existing `bootstrap/` | HCP projects and workspace bindings, GitHub bindings, phase trust, boundaries, workload and scheduler grants, access windows | No product deployment by the public workflow. No role can change its own trust or ceiling. |
| GptClaw foundation, existing `foundation/` plus separately scoped shared infrastructure root | Retained budget, admission and immutable per-project ECR repositories at existing addresses. Shared root owns VPC, routes, SGs, optional endpoints, cluster, ALB, listener, WAF, DNS parent, RDS, master secret management, parameters, backup policy, shared alarms and incident routing. | Product principals cannot write, replace or delete these. Protect state, ALB, RDS, identities and registry against deletion. |
| Foundation allocations keyed by immutable project and environment | Project-specific DNS zone or delegation, alias, ACM certificate and validation, listener certificate attachment, exact rules, priorities, target group, task and job SGs, DB access, logical database and role bootstrap, dedicated secret containers and rotation, budget allocation | No project code runs as administrator. No shared rule priority, wildcard hostname, shared login, shared app secret or project-controlled attachment to a sibling. |
| Private project, one HCP workspace per environment | Enrolment marker, log group, task revisions, ECS service, requested CPU, memory, desired count, optional bounded scaling, application alarms, migration definition and one-time trigger, approved image and release history | No raw state sharing, IAM administration, SG or routing edits, instance selection, master access, global scaling rights or unrestricted job dispatch. |
| Scoped build, execution, runtime and observation identities | CI pushes immutable images only to its own build repository. Execution pulls that image, injects only the appropriate secret and writes that log stream. Runtime has no AWS rights by default. Observers read approved metadata. | No infrastructure changes from build or runtime. No production credentials in Dev, PR checks or clients. No sibling logs, secrets, data, state or keys. |

Publish a versioned, per-project, non-secret binding from the accepted
inventory. Include repository and owner identity, project/environment,
account, region, workspace, contract generation, cluster, subnet and SG IDs,
target group and port, host, route fingerprint, ECR URL, role and secret
references, DB endpoint/name/generation, log group and resource limits.
Pin its digest in the private release. Validate producer, freshness, target
and prior generation before planning and applying. Change a binding in
two steps with backward compatibility and acknowledgement before removal.
Reject omissions and unknown versions. Never read another workspace's state.

### Preserve the two existing control paths

1. Continue [SPEC-055](../055-project-enrolment/technical-design.md) with
   complete retained roots. Verify actual addresses, owner, budget, existing
   issuer, private state, Dev marker and fresh no-change plans. Never replay
   initial bootstrap, repoint a live workspace at the full v1 root, copy state,
   import as proof of creation or use targeted applies. Only an independent
   reviewed administrative change may delegate new scoped rights.
2. Preserve the owner's existing `release/production` → pinned Actions
   publisher → `terraform/production` → HCP VCS enrolment path. First prove
   a single inert update with writes disabled, authenticated terminal HCP
   result for the exact generated SHA, workspace and run, then access removal,
   group creation, in-place tag change and clean refresh. A direct generated
   branch push can bypass Actions under the recorded trust decision. Keep
   that acceptance confined to enrolment. Never point auto-apply at the service.
3. **Proposed service transition.** Freeze publishing, reconcile both tips,
   pending runs and current inventory. Through administration disable VCS
   triggers and auto-apply before extending rights. Preserve project state,
   `terraform_data.enrolment` and `aws_cloudwatch_log_group.tasks[0]` with
   original tags, protection and 30-day retention. Adapt the VCS-only marker
   precondition for the approved archive path and prove a no-change transition
   with no new writes. Revoke unused publisher access. If this fails, keep
   service privileges off and restore only the last verified narrow binding.
4. Use [SPEC-054 exact-run controls](../054-production-launch/technical-design.md#the-only-provisioning-and-deployment-path)
   for services. The private workflow submits a pinned, complete root and
   validated data from a reviewed commit. Require independent, non-overridable
   plan checks and the project owner's confirmation of that same remote run
   through Actions. Preserve existing protections and the selected profile's
   build evidence. Restrict HCP dynamic AWS credentials to issuer, audience,
   organisation, project, workspace, phase, region and account. Plan is read-only.
   Apply has project-specific grants. Keep management and project paths separate.
5. Match original scanned build, source tree, digest, configuration, migration,
   prior release, backup, expiry, approved effects, request and run IDs. Reject
   stale inputs, drift, unexpected actions, unapproved replacements,
   arbitrary providers, provisioners, overrides, symlinks and extra files.
   Allow reviewed task revision replacement while protecting the previous
   digest and prohibiting shared changes. Serialise per target.
   On a lost response, observe the one run, lock and inventory before retry.
   An uncertain result freezes that target. Never force unlock or replay it.
   Confirm observed digest and health separately from HCP completion.

**Feasibility gate.** [HCP plan limits](https://developer.hashicorp.com/terraform/cloud-docs/overview#technical-limits)
and the [existing estimate](../055-project-enrolment/costs.md) give Free
one remote run at a time and 500 managed resources across the organisation.
The current reservation of 14 plus 42 per enrolment gives 434 at ten before
Dev, the shared root, services, rehearsals and recovery peaks. Count actual
addresses and concurrent growth, avoiding double counting. Queue runs.
Free cannot be assumed to provide v1's delegated teams and mandatory policy.
Before service grants, prove the required scoped credentials, policy enforcement
and feedback on the selected plan. Obtain an actual quote and owner review if
an upgrade is needed. Otherwise stop at enrolment. A future equivalent control
design would need its own review. Never use a standing owner token or the old
product API workflow to bridge this gap.

### Enforce indirect boundaries

Scope service and task-family ARNs, image access, log streams, secret ARNs,
KMS context and `iam:PassRole` to exact roles and destination services.
Separate execution, migration execution, scheduler and application roles.
Scheduler can run only the selected job revision in the assigned cluster.
Prohibit ECS Exec, role chaining, IAM and policy mutation, unreviewed service
integrations and project-controlled resource policies. Keep regional metadata
reads exceptional, inventoried and reviewed. Task definitions contain references
only. Never put credentials in plans, state, images, arguments, logs or evidence.

An [ECS service permission](https://docs.aws.amazon.com/service-authorization/latest/reference/list_amazonelasticcontainerservice.html)
alone does not constrain every nested field. A wrong SG or target group could
use service-linked powers. Restrict subnet, cluster, task definition and public
IP by supported IAM conditions. Enforce the full resolved SG set, target group,
network, image, task and scheduler inputs, role pair, count and ceilings against
the independent allocation in HCP. Deny unknown values, extraneous attachments
and untrusted modules. Restrict workspace administration and configuration
upload to the authorised path. If a sensitive action cannot be bounded there
and at the provider boundary, keep it in a foundation-controlled, per-project
operation or block admission. Test effective denials and indirect attachment
attempts before delegating. Tags alone confer no access.

## Egress decision

Use [Fargate task networking](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/fargate-task-networking.html)
with a public IPv4 on each approved low-volume service and one-off job.
This changes the private-task guarantee. The address is routable. Direct
inbound packets must be denied even when the application listens on all
interfaces. Any SG error now has greater consequences. Require explicit
approval for the service and job classes separately, including privileged
bootstrap and recovery. Use private endpoints if their risk is unacceptable.
Never switch modes automatically on failure.

| Actual need | Required path and restriction |
|---|---|
| DogStats SPEC-018 | Inbound API responses use the ALB connection. The application needs VPC DNS and verified TLS to its database. No external runtime HTTP integration, SES, photo store, mobile service, dependency install or CA download. Package dependencies and CA trust at build time. |
| Every cold start, replacement and job | Execution role uses regional ECR API for auth and ECR registry for manifest and pull, then S3 for layers. Use private same-region immutable images. Enable a shared S3 gateway endpoint on workload route tables with the regional ECR layer bucket allowed. No pull-through cache or public registry fetch. |
| Credentials and logs | HTTPS to Secrets Manager for injected values and CloudWatch Logs for the log driver. Authorise decrypt only where needed. Server-side decryption does not require an app KMS endpoint. No application STS, ECS API, monitoring or SSM call assumed. Add endpoints only for measured client calls. |
| Migration, provisioning and recovery | Same launch and log paths, no inbound rule. A dedicated job SG reaches only the approved DB endpoints on 5432. Stream transfers over verified TLS between selected endpoints. No dump on a runner. Schedulers and remote providers operate outside the task. |
| Future integrations | Register destinations, data leaving, credentials, timeouts, retries, spend cap and any fixed-IP requirement first. Endpoints alone cannot reach a third-party API. Approve public egress, isolated filtered egress or a priced exception. No silent internet fallback. |

Allow TCP 443 from the internet only to the ALB SG. Restrict its egress to
the per-project service SG on the TLS target port. Only that ALB SG can reach
each service there. No self, subnet, world or sibling ingress. No open default
SG. Only assigned service and job SGs can reach the private RDS SG on 5432.
Remove default allow-all egress. Permit workload outbound 443 to necessary
services and DB traffic as above. With public service endpoints this can mean
`0.0.0.0/0:443`. SGs cannot filter DNS names, and this permits arbitrary HTTPS,
including data exfiltration. IAM, constrained images, destination review and
logging reduce risk but cannot make it private. Guard SG attachment and drift.
Require private endpoints for a hard AWS-only boundary and review DNS egress
separately. Block public IPv6 assignment. Check direct-IP, cross-service,
unauthorised job, DB, wrong role and unapproved route denials in rehearsal. Use trusted, immutable
foundation images only for elevated jobs. If arbitrary outbound HTTPS is
incompatible with that access, require private jobs and reprice before use.

### Compare outbound paths

Incremental monthly USD for egress infrastructure only, excluding common ALB
addresses, ordinary transfer and Fargate. Let N be 730-hour task equivalents.
Example processing assumes 1 GB per project via interfaces or NAT after
routing S3 separately. See [rates](#monthly-aws-costs).

| Option | Fixed | Per project with one task | One / three / five / ten |
|---|---:|---:|---:|
| Public task, no NAT | 0 | 3.65 | 3.65 / 10.95 / 18.25 / 36.50 |
| Private, four shared interfaces in one AZ | 29.20 | 0.01 | 29.21 / 29.23 / 29.25 / 29.30 |
| Same interfaces in two AZs | 58.40 | 0.01 | 58.41 / 58.43 / 58.45 / 58.50 |
| Private, one zonal NAT and EIP | 36.50 | 0.045 | 36.55 / 36.64 / 36.73 / 36.95 |

- **Public** costs $0.005 per task-hour including surge and jobs. Dynamic
  source IPs suit the first application. Revisit at eight steady tasks.
- **Private** uses [ECR API, ECR Docker and S3](https://docs.aws.amazon.com/AmazonECR/latest/userguide/vpc-endpoints.html)
  plus [Secrets Manager and Logs](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/vpc-endpoints.html)
  for Linux Fargate 1.4.0. Four interface endpoints × $0.01 × 730 per AZ
  plus $0.01/GB. No ECS endpoint required. Use a private workload subnet
  without a default route, private DNS, endpoint SG ingress on 443 from
  eligible SGs, endpoint policies where supported and S3 prefix-list egress.
  An endpoint outage can prevent starts and logging. Before switching VPC-wide private DNS,
  authorise all dependent SGs and endpoint policies, including public tasks.
  Test a canary, then cold pulls, log delivery and rotation for every project.
  Restore previous egress and DNS and verify it before removing endpoints. One AZ is cheaper
  from nine equivalent AWS-only tasks at this volume. At ten it saves $7.20.
  Count only addresses actually removable, include cross-AZ charges and
  migrate one service at a time. Two endpoint sets buy resilience outside
  this profile.
- **Single NAT** costs 730 × ($0.045 + $0.005) plus $0.045/GB. It offers
  private task addresses and a stable source IP, still allows outbound
  exfiltration and adds a single failure point and potential cross-AZ cost.
  Consider only after showing both zero-NAT designs unsuitable or dearer,
  for example required fixed-IP third-party access. Reprice and review
  the shared impact first. Reject per-AZ NAT duplication and self-managed NAT.

## Ingress and abuse protection

Allocate stable listener priorities per project in a locked registry.
Validate exact host ownership, route regexes, methods, sources and target
ARN. Reject wildcard, overlapping or shadowing matches. Retain a foundation
default certificate independent of the first project, exact-host regional
ACM certs via SNI and [public DNS validation records](https://docs.aws.amazon.com/acm/latest/userguide/dns-renewal-validation.html).
Keep validation through renewal, alarm before expiry and test adding a
replacement before removing the prior certificate. Use Route 53 aliases,
TLS 1.2 or newer, strict desync handling, invalid header rejection and a
fixed 403 default. No HTTP listener, shared response cache or public probes.

Use `ip` target groups with HTTPS to private task IPs and HTTPS readiness.
Replace v1's cleartext 8080 target. Generate short-lived in-memory serving
keys and certificates at startup, refresh before expiry and test restarts.
[ALB encrypts but does not validate target certificates](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html).
Enforce identity through controlled registration and SGs. Workloads needing
cryptographic backend identity require a separate design. Enforce exact
host and method again in the app, except internal health checks on their
own path. Reject untrusted proxy headers, private routes and excessive
requests. Require authenticated sessions, resource-level authorisation,
finite request size and concurrency, secure cookies and CSRF controls where
applicable, restricted CORS and redacted logs.

Keep **one regional WAF web ACL** for the public ALB. Use two base rate rules
aggregated by source IP and normalised host, one general and one for
login attempts. Start with the DogStats limits of 600 and 30 requests per five minutes,
respectively. Match approved login paths, test case, port and encoded variants
and reject ambiguous hosts. Use the actual source IP, never a caller-supplied
forwarded address. [Rate aggregation](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-aggregation-options.html)
is approximate. Require transactional, cross-replica login throttling in
the project database, bounded password work and 429 responses in the API. Each host must have its own
budget. Alert on blocks and test isolation behind a shared client IP.
Keep the base rate rules stable across admissions. Match the DogStats login
path without enumerating tenants. [Changing rate settings or scope](https://docs.aws.amazon.com/waf/latest/developerguide/waf-rule-statement-type-rate-based-caveats.html)
resets counters. Price and review additional rules separately for exceptions.

Move the other three DogStats WAF checks to default-deny listener rules and
the app. Restrict setup by both tester /32 and explicit path. Never forward
operator probes from public clients. Test denial during partial changes.
This consolidation saves $3 per month at January rates. A restricted trial
could avoid the ACL with equivalent source controls after review. For a public
API, app-only throttling spends the smallest task's CPU before rejection and
does little to protect the shared origin. Keep early blocking despite the
$7 monthly premium plus requests. Re-evaluate at measured abuse, higher
false positives or different tenant policies. No premium rules by default.

## PostgreSQL isolation

Start trials with a supported standard-support engine version compatible
with the product, `db.t4g.micro`, 20 GiB encrypted gp3, Single-AZ, no replica.
Confirm version and class availability and measure memory and CPU credits.
Keep RDS deletion protection, Terraform destruction guards, final snapshots,
retained automated backups, approved patch windows and secret-safe server
logging. Enforce `rds.force_ssl`, the RDS CA bundle and
[`sslmode=verify-full`](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/PostgreSQL.Concepts.General.SSL.html)
against the actual endpoint, including after restore. Test wrong-host,
untrusted-CA and plaintext failure. Encrypt ECR, storage, secrets, logs,
snapshots and temporary media. Restrict key policies, backup access and
snapshot sharing to the authorised foundation.

| Principal | Allowed work |
|---|---|
| Foundation bootstrap | A pinned foundation-only job receives the RDS-managed administrator secret just in time. Create databases and roles, set grants, rotate, audit and retire. Separate job role, image, SG and log group. Accept typed allocation data only, never project SQL or project images under this identity. |
| Project owner role | Unique `NOLOGIN` role owns that project's database. No application membership. A separate non-login schema owner owns application objects inside it. |
| Project migrator | Dedicated restricted login can assume only its schema owner in its DB. Allow required schema DDL, ledger and data migration. No database ownership, role or database creation, replication, RDS admin, extension installation or grants on other projects. |
| Project runtime | Distinct login with CONNECT and schema USAGE, only required DML, sequences and approved routines. No DDL, elevated memberships, bypass privileges, cross-DB tools or migration secret. |

1. Terraform declares versioned, expiring one-shot Fargate jobs via the
   existing Scheduler pattern. No provisioners or direct CLI writes.
   Create a fresh database with connections initially disabled. Remove
   `PUBLIC` CONNECT and TEMP privileges before opening it to bootstrap.
   Restrict access to maintenance and template databases where supported.
   Check [default grants](https://www.postgresql.org/docs/17/ddl-priv.html)
   on every database, including restores. Revoke public schema creation,
   unnecessary routine EXECUTE and ambient grants. Configure defaults for
   the actual creating role for future objects. Use qualified names and
   a [trusted search path](https://www.postgresql.org/docs/17/ddl-schemas.html)
   excluding writable public schemas. Disallow unreviewed extensions, foreign
   servers, database links, shared privileged functions and global role grants.
2. PostgreSQL roles are instance-wide. Namespace them by immutable project
   and generation. Check direct and inherited grants in both directions.
   Some catalogue names and capacity signals remain visible. Trusted projects
   must accept that. SGs restrict the instance connection. Database grants
   isolate data. Neither provides hard CPU, I/O or storage partitions.
3. Use separate Secrets Manager values per project, environment and function.
   Bind ephemeral inputs to verified write-only versions or generate in
   the isolated bootstrap job. Use reference and generation only in the
   task definition. Rotate via a replacement login with the same narrow
   grants. Deploy fresh tasks, drain old connections, revoke the old login
   and prove the old credential fails. Account for temporary double pools.
   On failure keep the last safe generation usable or isolate the service.
4. For each product migration, verify the DB identity, schema generation,
   signed-off migration digest, prior client compatibility and recent
   restore-tested backup. Use a database-local lock, unique ledger key,
   finite timeout and single scheduler trigger with retries off. Record exit,
   actual schema and a runtime read/write and DDL denial before removing
   the schedule. Stop on unknown completion, lock contention or partial DDL.
   Reconcile actual effects before any repair. Expand first, switch clients,
   retire old schema only under later destructive scope. Never run migrations
   on application startup or pass a master secret into a product job.

### Capacity and scaling

Start with one process and a pool of two, zero overflow and a short checkout
timeout per task. Include every process, worker, probe, job, rotation and
deployment in the reservation. Use role and database connection limits as
[approximate backstops](https://www.postgresql.org/docs/17/sql-createrole.html).
For one task plus one surge and a single migration session, reserve five
per project. Ten such allocations need 50 usable sessions **plus** server,
operator, monitoring and recovery headroom. Check actual available slots,
memory per active query and a simultaneous load test before every admission.
Reserve at least 25% of usable connections for operations after engine
reserves. Do not count an unused maximum twice or assume ten fit a micro.

Limit concurrent requests, worker counts, query size and retries. Set
statement, lock and idle transaction timeouts, constrain temporary files
where supported and monitor per-DB size, blocking and query latency. Role
defaults can be relaxed by clients and space limits are imperfect. Use
admission budgets, backpressure, a project stop procedure and early exit
to dedicated infrastructure for unreliable neighbours.

The project owner reviews these proposed trial gates before use.

- At expected peak and a 2× burst, exercise login hashing, normal writes,
  readiness, TLS startup and replacement. Require zero OOMs, no lost writes
  and agreed p95 and error budgets. If memory exceeds 80% or CPU exceeds
  70% for 15 minutes, test 0.5 vCPU/1 GiB or a higher memory step, then
  increase task count only for measured demand. Add bounded target tracking
  only with connection, quota and budget approval, initially 1–2 at 60%
  CPU with cooldowns and rollback to one. Account for maximum surge.
- Pause admission at 75% usable DB connections, less than 25% free storage,
  projected exhaustion before the next review, declining CPU credits or
  sustained memory, CPU or I/O pressure. Identify the source and throttle
  that project first. Investigate runaway queries, then test a larger class
  or gp3 allocation. Resize through a coordinated foundation maintenance
  plan with recent restore proof, outage notice and all-project checks.
  Storage growth is not reversible in place. Never resize shared RDS from
  an application deployment.

## Recovery and disaster response

Set [automated retention](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_WorkingWithAutomatedBackups.BackupRetention.html)
to 14 days initially. Review data retention and residency jointly. Check
backup status and latest restorable time before migration and daily. Propose
an operational recovery point objective of 15 minutes for recoverable
instance loss and four hours to restore service, subject to timed proof
and owner agreement. A deliberate older corruption recovery point needs
its own loss decision. Drill before launch, quarterly and after material
engine, data-volume or access changes. Record elapsed time from detection
to verified service and the difference between last acknowledged and
last recovered writes.

[RDS PITR creates a new instance](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PIT.html)
containing **all** projects. It cannot rewind one database in place.

```text
live RDS     A fenced · B still writing ────────────────────── B unchanged
     │
     └─ PITR at approved UTC time → quarantined instance (A + B)
                                      │ selected A only
                                      ▼
                        clean A generation → verify → switch A only
```

1. Close only A's route, pause jobs and sends, block writers, drain sessions
   and preserve the source. Record incident, last good point, later writes,
   actual backup window and permitted data loss. Stop if provenance, time,
   disk headroom or authority is uncertain. Monitor B continuously.
2. Through the foundation workflow restore to a uniquely named, encrypted
   private instance with an isolated SG and no normal task access. Restrict
   all-project backup and clone access to trusted recovery operators.
   Verify the target, engine, settings and point. Rotate clone credentials
   and restrict extraction to A. Never give a project the clone or master.
3. Transfer [only A](https://www.postgresql.org/docs/17/app-pgdump.html)
   over TLS using a compatible pinned client. Restore into a fresh A database
   on the original instance if there is measured headroom, otherwise into a
   clean dedicated target. Exclude global roles, ownership and ACL replay.
   Inspect the [restore contents](https://www.postgresql.org/docs/17/app-pgrestore.html)
   and run as the restricted destination schema owner. Reapply vetted grants
   and new credentials. Avoid persistent exports. Protect and expire any
   authorised spool. Bound restore I/O and stop if B's health deteriorates.
4. Check schema, constraints, sequences, counts, known records, identity
   denials and a reversible write. Reconcile later transactions, sessions,
   revocations, deletion requests and side effects. Prevent duplicate sends.
   Obtain a loss decision before switching only A's versioned binding.
   Prove reopening, B's newer writes and unchanged configuration. Keep the
   old A fenced. Before new writes a failed switch can revert the binding.
   After writes, fence and reconcile again before reversal or roll forward.
5. Retain sources and backups until explicit disposition. Inventory and
   price the clone, residual snapshots, jobs and temporary secrets. Remove
   authorised copies through reviewed Terraform changes with a deadline.
   Never restore retired projects or revoked access just because they
   appear in a snapshot.

For a lost primary or shared corruption, declare a platform incident, freeze
changes, fence all writers and rebuild in a healthy AZ from verified private
backups. Reconcile the current registry and grants, rotate access and test
each database before reopening each project. A cluster, VPC or ALB failure
can affect everyone. Restore reviewed configuration, check DNS, certificates
and targets, then verify every journey. A single failed task interrupts only
its project until replacement. For regional loss there is no warm site or
guaranteed recovery time. Wait for regional recovery unless an independently
approved copy and rebuild plan exists. In-region backups cannot protect
against permanent regional loss. Require another profile for that risk.

## Project lifecycle

**Onboard.** The project owner records the launch plan, approved load,
cost allocation, responder, data class, outbound destinations, loss and
time limits, outage tolerance and retention. Under the account lock check
the last accepted registry, reserved and retired identities, Dev and temporary
CIDRs, target ownership, domain control, routing overlaps and all peak quotas.
Use permanent keys, never array positions. For example reserve one binding
and five public rules per similar API plus transient setup space. Ten consume
60 steady rules. Check [ALB limits](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-limits.html)
including the typical 100 non-default rules and 25 additional certificates,
address capacity, SG rules, target groups, WAF capacity, ENIs, Fargate vCPUs,
DB and HCP headroom at the actual target. Reject conflicts before changing
anything. Keep partial registration pending and resume from observations.

**Launch closed.** Provision the foundation once, then the named allocation.
Bind the target group to the listener before ECS registration using a
rule matching the exact host, readiness path and a reserved, non-routable
[source IP condition](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/rule-condition-types.html).
Verify the condition against the connection source. Ignore forwarded headers.
Keep external traffic denied. Bootstrap the empty project database, apply
migrations and start the measured task.
Verify internal readiness, current identity and backup. ALB can
[forward to unhealthy targets](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html)
when all targets fail. Enforce readiness in the application and withdraw by
listener rule, never by failed health alone. Rehearse the exact scanned digest
on the isolated target before production. Open only the approved tester
source, close setup routes and verify denial, then separately approve public
rules and DNS. Roll back first launch by denying the host, stopping jobs and
preserving all writes.

**Upgrade or roll back.** Use a single stable service and target group
for compatible releases. A reviewed deployment authorises routing only
after container and ALB readiness. Use a
[rolling deployment](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service_definition_parameters.html)
with 100% minimum healthy and 200% maximum at count one. Keep the previous
task during the bounded extra task's startup. Verify failed readiness leaves
the prior version serving. Stop progression on circuit breaker, expiry or
alarm, inspect active revisions and reconcile through a reviewed forward
commit pinning the previous digest and compatible configuration. Keep both
digests retained. Never undo a migration blindly. Close that host and roll
forward or use the restore procedure for incompatibility. Check drains,
schema, client compatibility, error rate and actual release after the agreed
observation window. Avoid duplicate workers by fencing and idempotency.
For incompatible overlap or a required separate switch, use a time-boxed
candidate and separately reviewed cutover, or an approved closed maintenance
window. Retire additional capacity immediately after verification. Record
source, digest, migration generation, configuration, Actions and HCP receipts,
observations, prior version and recovery in that project's private history.

**Operate.** Page the project responder for target health, errors, latency,
CPU, memory and certificate expiry. Page the foundation responder for ALB
5xx, blocked traffic spikes, DB CPU, free storage, free memory and connections.
Use native metrics, 30-day redacted project log groups, restricted shared
telemetry, a backup freshness review and credit and quota trends. Never
log bodies, raw query strings, credentials or tokens. Preserve the existing
80% account alert. Track projected and actual costs by project/environment,
attribute untaggable shared charges separately and alert on allocation
overrun. Confirm delivery without manufacturing spend. Freeze admission
on missing visibility. On overload drain or rate-limit only the affected
project and verify neighbours before considering a shared change.

**Retire.** Obtain project-specific scope and a retention decision. Block
the exact host, prove denial through cached DNS, withdraw its alias and pause
jobs and scaling. Drain tasks, revoke logins and active sessions. Preserve a
verified project export if required. Keep the immutable registry and history
under protection. Review a project-only removal plan, remove the service
before the target group, remove its rules, certificate association and DNS
validation only after dependency checks. Revoke grants, publisher and build
access, then retire the workspace after reconciliation. Remove its DB, roles,
keys, logs or retained images only under separate authorised dispositions.
A physical backup may hold its data until expiry. Reject shared admission
if that conflicts with erasure obligations. Tombstone identifiers. Check
remaining costs, the shared inventory and a continuous neighbour write/read
probe, same digest, grants and no-change plan before closing. An interrupted
removal stays closed and resumable. Never cascade a shared destroy.

### Moving to dedicated production

Move for stronger isolation, different engine versions or retention,
incompatible egress, repeated contention, missed recovery targets or a
commercial need for higher availability. First resize a single service,
then review bounded scaling or a shared DB increase when safe. A project
may move just its DB before leaving the VPC, ALB or cluster.

Prepare a separately priced, approved destination with independent state,
roles, SGs, keys, logs, protected RDS and, where needed, separate VPC,
ingress, cluster or account. Use the same image, binding contract and
project hostname. Rehearse a project-only logical copy, then fence that
project, make a final consistent transfer, verify data and change its
binding or DNS after TTL preparation. Keep the old path closed but recoverable
until reconciliation and sign-off. Use the restore rollback rules for new
writes. Release only that allocation. For HA, price Multi-AZ RDS, at least
two healthy tasks across AZs and resilient egress together. Test failover,
connection renewal and recovery before claiming availability. Do not build
idle dedicated capacity.

## Required changes before adoption

| Source | Reuse and required amendment |
|---|---|
| [SPEC-054](../054-production-launch/spec.md) and [platform architecture](../platform/architecture.md#63-production-data-plane) | Preserve PL-01–10, inventory, same-digest staging, security and PL-AC09 isolation. Add shared ownership to the default per-VPC model. Explicitly revise private-task placement, slot and traffic-switch semantics for compatible rolling upgrades under PL-AC07. Retain failed-readiness and independent recovery proof. Keep existing dedicated, static, mail and reviewed profiles intact. |
| [SPEC-055](../055-project-enrolment/spec.md) and [registration](../../runbooks/register-production-project.md) | Retain EN-01–05 and enrolment-only grants. Version the CIDR reservation as a shared-network reference plus SG, hostname, priority and quota allocations. Extend inventory and cost checks, record the post-enrolment workflow transition and update [deployment](../../runbooks/deploy-enrolled-project.md) and recovery procedures. No silent change to existing users. |
| [Launch kit](../../templates/production/v1/README.md) | Add a versioned opt-in successor. Extend `enrol.py`, `inventory.py`, registration schemas, continuation roots and foundation registry for ownership and collision checks. Split `product/network.tf`, `ingress.tf`, `firewall.tf`, `database.tf` and `operations.tf` by writer. Omit per-project NATs, EIPs, cluster, ALB, ACL, RDS and fixed pilot routes. Retain DNS validation, logging, encryption and destruction guards. |
| [Product root](../../templates/production/v1/product/) | Change `variables.tf`, `service.tf` and `migration.tf` together. Replace fixed 512/1024, two-task default and mandatory autoscaling. Retain `assign_public_ip = false` and private subnets unless the allocation explicitly selects public subnets and `true` for that service or job. Remove unconditional desired-count ignore when scaling is off. Split master bootstrap from migrator, remove pilot users and route dependencies, take verified bindings, TLS targets and project-specific alarms. |
| [Workflows](../../.github/workflows/) and [plan policy](../../templates/production/v1/foundation/launch.rego) | Keep `foundation-registration.yml`, `enrolment-publish.yml` and narrow caller contracts distinct. Add reviewed shared and service roots, pinned private build and release callers, scoped dispatch and separate confirmation. Extend `launch.py`, `release.py`, review preconditions, policy, probes, inventory, runbooks and skill references for retained enrolment no-ops at first launch, stable service history, external DB generation and restore. Reject arbitrary prior addresses. Preserve mandatory checks and prohibit direct AWS steps. |
| Private DogStats SPEC-018 | Amend DS018-R01/R03/R04 and AC02/AC04 for reserved infrastructure, explicit public ENI decision, direct denial and logical DB recovery. Amend R02 and the branch decision for post-T03 service approvals. Preserve R05 and all five evidence gates. Reprice T02, complete T03b–d first and revisit T04–07. Pin the reviewed successor in product CI and release adapters, replacing per-tier address lists and the unindexed service log address. Keep legacy `launch.yml` disabled for enrolment. |
| Private API adaptation | Preserve the non-root release image, CA trust, external route guard, OpenAPI and Alembic history. Change `services/rds.py`, `services/database.py`, job inputs and release checks for a provisioned empty DB, configurable generation, trusted schema, smaller pools and no project master. Add target TLS. Remove remaining demo exposure, sample SQL, pilot user maps and mail rights from the adaptation only. Verify the actual exposed routes and both contract snapshots. |

### Verification contract

Use the [engineering index](../../templates/projects/engineering/README.md),
[working journey](../../templates/projects/engineering/delivery.md) and
[production CI](../../.github/workflows/production-templates.yml).
The [tasks](tasks.md#verification-commands-for-future-changes) map commands.
Retain the pinned Terraform and AWS provider contracts, isolated root tests,
OPA and synthetic workflow checks. Include new roots and both modes in CI.
Platform scripts use the existing Python contract suites. Application-only
Black, type and coverage conventions do not automatically apply to those
scripts. The project owner must review uncovered policy or workflow gaps
before delegation.

For the product retain frozen locks, isort, Black, Ruff, strict mypy, pytest
with 80% statement and branch floors for critical modules, Bandit, dependency
audits, image build and scan, disposable migrations, prior-client and API
compatibility, performance and mobile regression checks including Prettier,
ESLint, strict types, interactions and export. Keep existing `required` CI.
No screen, native binary, web interface or store change is proposed. Device
and accessibility comparisons apply if that scope changes. Keep the first
demonstration focused on the real persistence journey. A local mock cannot
close live acceptance.

## Monthly AWS costs

**Decision estimate, USD, 1 January 2027.** Use US East (N. Virginia),
`us-east-1`, the [SPEC-055 pricing region](../055-project-enrolment/costs.md).
DogStats T02 must confirm the actual registration before spend. Its Oregon
mock is a fixture. Reprice if the target differs. Use 730 hours, on-demand
Linux x86, no promotional credits, free-tier allowances, Spot, reservations
or commitments. Totals use unrounded rates, then round half up to cents.
These scenarios estimate AWS charges. Actual usage and capacity remain unmeasured.

**Existing proposal.** Price the private DogStats product root's two zonal
NATs and EIPs, one regional ALB, one active slot at the default two
0.5 vCPU/1 GiB tasks, scaling to four, five WAF rules, eight explicit
single-metric alarms plus an allowance for two scaling alarms. Its test
fixture supplies a Single-AZ `db.t4g.medium`, 30 GiB gp3 and 14 days of
backups. Instance class, storage and Multi-AZ are required inputs, with no
approved size. No second steady slot, Multi-AZ premium or permanent staging
is attributed to the proposal. A micro and 20 GiB instead would reduce
its model by $36.92 to **$160.63** including usage.

**Shared comparison.** Hold the micro and 20 GiB constant to isolate
marginal costs. Use one 256 CPU unit, 512 MiB task per app, public task IPs,
two shared WAF rules and six shared plus six per-app alarms. Include one
RDS-managed master secret, two DB secrets and one SPEC-055 publisher secret
per project for a conservative overlap assumption. Subtract $0.40 per
project when the publisher key is retired. Assume one delegated hosted
zone per project and an existing parent. No customer-managed key fee or
real mail. Price a larger database before admission if load requires it.

| Monthly line | Existing DogStats | Shared 1 | Shared 3 | Shared 5 | Shared 10 |
|---|---:|---:|---:|---:|---:|
| ALB hours | 16.43 | 16.43 | 16.43 | 16.43 | 16.43 |
| ALB public IPv4, two minimum | 7.30 | 7.30 | 7.30 | 7.30 | 7.30 |
| NAT gateway hours | 65.70 | 0 | 0 | 0 | 0 |
| NAT public IPv4 | 7.30 | 0 | 0 | 0 | 0 |
| Fargate CPU and memory | 36.04 | 9.01 | 27.03 | 45.05 | 90.10 |
| Task public IPv4 | 0 | 3.65 | 10.95 | 18.25 | 36.50 |
| RDS PostgreSQL compute | 47.45 | 11.68 | 11.68 | 11.68 | 11.68 |
| Database gp3 | 3.45 | 2.30 | 2.30 | 2.30 | 2.30 |
| WAF ACL and rules | 10.00 | 7.00 | 7.00 | 7.00 | 7.00 |
| Secrets Manager | 1.60 | 1.60 | 4.00 | 6.40 | 12.40 |
| Route 53 zones | 0.50 | 0.50 | 1.50 | 2.50 | 5.00 |
| Standard alarm metrics | 1.00 | 1.20 | 2.40 | 3.60 | 6.60 |
| **Recurring before usage** | **196.77** | **60.67** | **90.59** | **120.51** | **195.31** |
| Example usage below | 0.79 | 0.70 | 2.09 | 3.49 | 6.98 |
| **Total with light use** | **197.55** | **61.36** | **92.68** | **124.00** | **202.29** |
| **Average per project** | **197.55** | **61.36** | **30.89** | **24.80** | **20.23** |

### Reproduce the totals

- Shared fixed = 730 × (0.0225 + 2 × 0.005 + 0.016) + 20 × 0.115 +
  5 + 2 + 0.40 + 6 × 0.10 = **$45.705**.
- Per application = 730 × (0.25 × 0.04048 + 0.5 × 0.004445 + 0.005) +
  3 × 0.40 + 0.50 + 6 × 0.10 = **$14.960025**. Compute alone is
  $9.010025. Compute plus the task address is $12.660025.
- Existing fixed = 730 × (0.0225 + 4 × 0.005 + 2 × 0.045 +
  2 × (0.5 × 0.04048 + 0.004445) + 0.065) + 30 × 0.115 +
  5 + 5 + 4 × 0.40 + 0.50 + 10 × 0.10 = **$196.7651**.

| Example usage per app per month | Calculation | USD |
|---|---|---:|
| ALB processed bytes dominate, 5 GB | 5 LCU-hours × 0.008 | 0.040 |
| WAF, 100,000 ordinary requests | 0.1 million × 0.60 | 0.060 |
| Internet out, 3 GB of the 5 GB | 3 × 0.09 | 0.270 |
| Standard log ingestion and compressed retention | 0.25 GB × 0.50 + 0.1 GB-month × 0.03 | 0.128 |
| Private ECR storage | 1 GB-month × 0.10 | 0.100 |
| Secret API reads | 1,000 × 0.05 / 10,000 | 0.005 |
| Additional billable backup storage | 1 GB-month × 0.095 | 0.095 |
| **Total** | **Add per project** | **0.698** |

Existing NAT processing adds 2 GB × $0.045 = $0.09 for traffic including
image layers. Shared public mode adds none. Assume smooth traffic, small
TLS keys, no reserved LCUs and low concurrency. For each hour take the
largest of new connections/s ÷ 25, active connections/min ÷ 3,000, GB/h
and billable rule evaluations/s ÷ 1,000 after the first ten rules per
request. At ten apps even 60 rules × 1 million requests spread over
2,628,000 seconds yield under 0.023 rule LCUs versus 50/730 = 0.0685
byte LCUs. Recompute with actual peaks. Extra ALB addresses add $3.65
each per full month. Assume local DB traffic for comparison. Budget
$0.01/GB per applicable charged side for cross-AZ traffic, including the
compute side for remote DB access. Model same-region ECR pulls, S3 gateway,
standard ACM integration, ALB alias queries and ECS cluster management
without separate recurring fees.

### Sensitivity and temporary capacity

- **First app.** The ALB with two addresses, micro plus storage and one
  public task already cost $50.37 before WAF, secrets, monitoring, DNS or
  traffic. Dropping WAF saves $7.06 at example usage, leaving $54.30.
  The $40 target is unrealistic with these components. Shared production
  saves about $136.19/month on the illustrated first deployment. The
  additional task and IP meet the $10–15 goal. All-in incremental light
  use is $15.66 before any shared capacity change.
- **Network.** One app using four private endpoints in one AZ totals
  $86.92 with the same example usage, or $94.26 via one NAT. At ten,
  endpoints bring $202.29 down to $195.09. Re-evaluate using the
  [outbound comparison](#compare-outbound-paths) at actual task count.
- **Database.** A Single-AZ small at $0.032/h adds $11.68, a medium
  at $0.065/h adds $35.77 over micro. For example five on small cost
  $135.68 and ten on medium cost $238.06 before networking changes.
  Another 10 GiB adds $1.15. Surplus burst credits cost $0.075/vCPU-hour.
  A two-instance Multi-AZ micro at $0.032/h and $0.23/GB-month adds
  $13.98 over the baseline DB. Price backup growth, engine support and
  new I/O separately.
- **Compute.** Doubling to 0.5/1 on the same address adds $9.01/month.
  An extra small public task adds $12.66/month plus traffic and any
  alarms. ARM64 at $0.03238/vCPU-hour and $0.00356/GB-hour would cost
  $7.21 compute-only. The current build targets amd64. Require tested
  dependencies, build, scan and same-digest rehearsal before switching.
- **Transient.** A 15-minute small surge costs $0.00434. A ten-minute
  0.5/1 migration with IPv4 costs $0.00495. Linux tasks and public IPs
  have a 60-second minimum. A 24-hour isolated rehearsal at the one-app
  rate costs about $2.48 before usage, using (60.665025 − 0.50) × 24/730
  plus a full zone fee. Four hours of micro restore overlap adds about
  $0.079 for compute, 20 GiB and a master secret. Add job time, any endpoints,
  larger source size, retained snapshots and transfer. Round partial ALB and
  interface endpoint hours up. RDS instance changes have a ten-minute minimum.
- **Outside the model.** Record actual domain renewal, non-alias DNS,
  notifications, scans beyond basic, KMS requests, log queries, custom
  metrics, temporary schedules, tax, support and any paid CI or HCP plan
  before approval. No significant volumes for these are assumed. Use the
  actual registry and billing plan. The AWS table does not establish HCP
  capacity or a total delivery budget.

### Price evidence and refresh

Checked public AWS pricing and regional On-Demand offers on 1 January 2027.
The linked versions identify the rate inputs. To repeat, use the
[AWS bulk catalogue](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/using-the-aws-price-list-bulk-api.html),
select `current` in place of the version and match region, usage type, engine,
deployment, unit and first paid tier. Record the new version and recompute
all rows. No customer account or paid estimator is needed.

| Meter | Public rate evidence |
|---|---|
| Compute | [Fargate](https://aws.amazon.com/fargate/pricing/) · [ECS offer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonECS/20261210175500/us-east-1/index.json) · [ECS orchestration](https://aws.amazon.com/ecs/pricing/). Linux x86 $0.04048/vCPU-hour and $0.004445/GB-hour. |
| Database | [RDS PostgreSQL](https://aws.amazon.com/rds/postgresql/pricing/) · [RDS offer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonRDS/20261218175724/us-east-1/index.json). PostgreSQL operation `CreateDBInstance:0014`, Single-AZ micro SKU `9HPEGXQTDDGH53C9`, gp3 `KYVYY29G957PKY3B`, additional backups `6W8ECRFVDATCER7J`. Check [storage thresholds](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/CHAP_Storage.html). |
| Ingress | [ALB pricing](https://aws.amazon.com/elasticloadbalancing/pricing/) · [ELB offer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSELB/20261210175411/us-east-1/index.json). $0.0225/hour and $0.008/LCU-hour. |
| Network | [VPC and NAT](https://aws.amazon.com/vpc/pricing/) · [PrivateLink](https://aws.amazon.com/privatelink/pricing/) · [VPC offer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonVPC/20261214171413/us-east-1/index.json). [EC2 offer, large CSV](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonEC2/20261229175456/us-east-1/index.csv) NAT SKUs `M2YSHUBETB3JX4M4` and `59S5R83GFPUAGVR5`. [Transfer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSDataTransfer/20261216201215/us-east-1/index.json) · [RDS cross-AZ](https://aws.amazon.com/rds/pricing/). |
| Security and DNS | [WAF](https://aws.amazon.com/waf/pricing/) · [ACM](https://aws.amazon.com/certificate-manager/pricing/) · [Route 53](https://aws.amazon.com/route53/pricing/) · [Secrets Manager](https://aws.amazon.com/secrets-manager/pricing/). Standard public zones at $0.50 for the first 25. |
| Operations | [CloudWatch](https://aws.amazon.com/cloudwatch/pricing/) · [CloudWatch offer](https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonCloudWatch/20261217171758/us-east-1/index.json) · [Auto Scaling](https://aws.amazon.com/autoscaling/pricing/) · [ECR](https://aws.amazon.com/ecr/pricing/). $0.10 per standard alarm metric-month and $0.10 per stored image GB-month. |

[AWS WAF's announced change](https://aws.amazon.com/waf/pricing/) from
1 February 2027 replaces the $5 ACL and $1 per rule with $0.01 per protected
resource-hour for this case. At 730 hours and ordinary requests only, use
$7.30 per ALB plus $0.60 per million requests. That subtracts $2.70 from
the existing proposal and adds $0.30 to each shared total. Recheck the
effective date and any premium features at review.
