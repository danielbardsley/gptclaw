# SPEC-056 · Shared AWS production for small applications

**Draft · 1 January 2027 · Project owner · PRD-014**

[Design and costs](technical-design.md) · [Tasks](tasks.md) · [Acceptance](acceptance.md) ·
[Production catalogue](../platform/features.md#16-production-promotion)

## Decision for review

Run DogStats first. A customer of a future project should be able to keep
working while DogStats deploys, rolls back, restores a database or leaves
the platform. Pay once for regional ingress and a small managed database.
Pay for each application's own container and its actual demand.

Choose **shared production** by default for trusted, low-traffic projects
that accept shared capacity, maintenance and failure risk. Use one ECS
cluster, one HTTPS Application Load Balancer (ALB) and one private Single-AZ
RDS for PostgreSQL instance in a production-only VPC. Start with one Fargate
task per project. Propose zero NAT gateways, a public IPv4 address for task
egress and security groups that admit application traffic only from the ALB.
Retain one shared AWS WAF for public traffic. The
[monthly model](technical-design.md#monthly-aws-costs) puts the first app at
**$61.36** with light use and another at **$14.96 before usage or resizing**.
These are AWS costs only. HCP Terraform Free lacks the scoped teams and
mandatory policy configuration assumed by the full release kit. Proving
and pricing the [service release controls](technical-design.md#preserve-the-two-existing-control-paths)
is a prerequisite for service permissions.

**Dedicated production** is the exit for independent failure domains,
stronger isolation, incompatible data policies or sustained load. Specify
the move now. Build and price the selected components only when needed.
Neither profile requires an operator-managed production EC2 host.

The project owner accepts interruption during an AZ failure and brief
deploy or maintenance outages. A shared outage can affect every project.
This is unsuitable for an uptime guarantee, hard per-project database
resource isolation or independent physical backup custody. A project with
stricter needs must use an approved alternative before admission.

## Scope and decisions still needed

This proposal extends [SPEC-054](../054-production-launch/spec.md) and
[SPEC-055](../055-project-enrolment/spec.md). It does not amend those
approvals, existing enrolments or the private DogStats SPEC-018. Until
reviewed changes land, existing private-task and launch requirements apply.
The project owner must decide on the
[network exception](technical-design.md#egress-decision), shared trust and
recovery boundary, release controls and costs before adoption. Retain the
private-task option if public addresses are unacceptable. Confirm region,
allocation, load test, outage budget, recovery objectives and spending limits
in each private registration.

Only documentation and its review PR are in scope now. Specification approval,
implementation, live trials, spend, access grants, public exposure, restore
and promotion are separate decisions. No standing staging stack, permanent
second release, standby, read replica, new mail service, mobile distribution,
production data movement or dedicated build is requested.

## Requirements

| ID | Required outcome |
|---|---|
| SP-01 | Share the VPC, subnets, cluster, regional ALB, certificate management, database instance, monitoring and cost controls under one foundation. Reserve extra AZ subnets where required. Keep Dev and temporary rehearsals independent of production. |
| SP-02 | Give each project a unique repository binding, Terraform state, scoped identities, immutable image registry, service, task family, logs, secrets, domain, target group, routing allocation and release history. Block writes to shared or neighbouring assets and access to their private data. |
| SP-03 | Preserve committed code → GitHub Actions → HCP Terraform → AWS for every asset change. Preserve exact approval scope, enrolment proof, state identity, secret handling, drift detection and interruption recovery. |
| SP-04 | Publish only authorised HTTPS methods and paths. Verify host ownership, renewal, target encryption, authentication, authorisation, abuse controls, direct-access denial and per-workload egress. Keep RDS private in every mode. |
| SP-05 | Isolate each database, owner, migrator and runtime. Support independent compatible migrations, rotation, bounded connections and workload admission. Keep cluster administration outside project code. |
| SP-06 | Deploy one measured task by default, starting trials at 0.25 vCPU and 512 MiB. Permit per-service resizing and bounded scaling. Rehearse the exact digest, preserve a compatible rollback and release temporary capacity. |
| SP-07 | Protect encrypted data against deletion. Prove automated backups, point-in-time recovery (PITR), isolated project restore, loss reconciliation and coordinated platform recovery. |
| SP-08 | Onboard, observe, contain, upgrade and retire a project independently. Preserve unaffected services, historical IDs and retained data. Test alerts, capacity limits and recovery ownership. |
| SP-09 | Compare current regional list costs at one, three, five and ten projects with the existing DogStats proposal. Show sensitivity to networking, growth and temporary use. Block unpriced or over-budget adoption. |
| SP-10 | Prove the first product journey and define when to increase shared capacity, isolate a project or adopt Multi-AZ. Keep existing product and platform acceptance separate. |

## Acceptance criteria

The project owner reviews the evidence in the [acceptance record](acceptance.md).
Implementation criteria require authorised observations alongside negative tests.

| ID | Pass condition | Requirements |
|---|---|---|
| SP-AC01 | Recompute all five cases from dated rates to the displayed cents. Review assumptions, regional fit, alternatives, peak quotas, HCP feasibility and financial limits. | SP-01, SP-09 |
| SP-AC02 | Verify existing state and budget, marker, two bounded deployments and clean refreshes. Prove isolated role sessions, exact run approval, one outcome after a lost receipt and refusal of stale, escalated or cross-project changes. | SP-02, SP-03 |
| SP-AC03 | A two-project inventory shows one shared stack, distinct project allocations, one task each and zero NATs. Prove route, TLS and renewal controls, cold start, job egress, throttling and denial of direct, sibling and unintended access. | SP-01, SP-02, SP-04 |
| SP-AC04 | Two populated databases reject crossed logins, runtime DDL and excess connections. Exercise rotation, retained-row upgrade, interrupted and replayed migration, schema checks and continued neighbour reads and writes. | SP-05, SP-08 |
| SP-AC05 | In temporary rehearsal and then on the approved production host, save a synthetic dog, replace the serving task, sign in again and retrieve it. Prove retry safety and household isolation. Verify unchanged private Dev and capture. | SP-04, SP-06, SP-10 |
| SP-AC06 | Demonstrate an independent upgrade, failed readiness, compatible rollback and incompatible recovery. Check service identity, data, surge cleanup, measured resource envelope and scaling limits. | SP-05, SP-06, SP-08 |
| SP-AC07 | Restore one database to an agreed point with the other advancing throughout. Verify access, integrity, writes, time and loss against agreed limits. Exercise whole-platform recovery on isolated fixtures and account for every retained copy. | SP-05, SP-07 |
| SP-AC08 | Admit and retire a second project. Prove alerts arrive, overload is contained and the first project's probes, data, digest, access and no-change plan remain intact. Verify shared protections, cost attribution, cleanup and a rehearsed exit decision. | SP-01, SP-02, SP-08, SP-09, SP-10 |

PRD-014 stays Draft pending review. Delivery requires a merged implementation,
all eight criteria passed and project owner acceptance. A documentation merge
cannot close prior trials or approve a product release.
