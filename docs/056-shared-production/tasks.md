# Tasks 056 · Shared production

**Draft · 1 January 2027 · Project owner**

[Specification](spec.md) · [Technical design](technical-design.md) · [Acceptance](acceptance.md)

Only the planning work is authorised. Each later phase has its own exit
evidence. The project owner reviews decisions, grants separate live scope
and accepts results. A merged planning PR gives no permission to run trials.

## Phase 0 · Review the design

- [x] **SP-T01** Review GptClaw 054 and 055, the launch kit, workflows,
  DogStats 018 and its product adaptation. Compare regional prices, define
  ownership and recovery, and draft both profiles. See the
  [source record](acceptance.md#planning-evidence).
- [ ] **SP-T02** Review the design PR. Confirm or revise public ENI scope
  for each task class, WAF consolidation, shared database trust, rolling
  cutover, HCP controls and financial envelope. Record specification
  disposition separately from subsequent implementation authorisation.

**Exit** · Accepted decisions and a reconciled cost model. Keep the stricter
existing requirements until the corresponding amendments are approved.

## Phase 1 · Contracts and isolation, after implementation authorisation

- [ ] **SP-T03** Amend 054, 055 and the private 018 through their respective
  reviews. Preserve prior IDs and evidence. Update registry, inventory,
  workflows, approval records and runbooks for the two control paths.
  Count actual HCP peak resources and review plan capabilities and costs.
  Prove receipt correlation, denied escalation, unaltered retained addresses,
  VCS freeze and no-change transition on fixtures.
- [ ] **SP-T04** Introduce versioned shared foundation and allocation roots.
  Test two concurrent synthetic registrations, address and priority conflicts,
  stale bindings, SG attachment, target substitution, invalid DNS, route
  shadowing, quota and budget exhaustion, failed rotation and partial removal.
  Test continued support for existing private-task profiles.
- [ ] **SP-T05** Add service and job bindings, bounded task sizing, HTTPS
  targets and rollout history. Split administrator, migrator and runtime.
  Test schema grants and defaults, rotation, pool exhaustion, migration
  interruption, wrong backup, selective restore and withdrawal on disposable
  fixtures. Extend plan policy, CI matrices, operator and recovery guides,
  portable references and negative tests. Run the checks below.

**Exit** · Reviewed implementation PRs, offline evidence and passing relevant
CI. No live activation from fixture results.

## Phase 2 · Establish the pilot

- [ ] **SP-T06** Finish private T02 and T03b–d under specific registration
  scope. Reconcile 054 T05f and 055 EN-AC01–05, original budget, Dev,
  no-change roots, installer access closure, inert proof, two bounded pushes
  and identity checks. Record alert receipt only when observed. Before new
  grants, verify the independent policy, credential and approval path in
  isolation. Stop at the last proven scope if unavailable.
- [ ] **SP-T07** Adapt the private API and release adapter. Inventory actual
  routes and OpenAPI, remove starter-only paths, users, mail, sample data,
  obsolete configuration and dependent tests. Retain internal readiness,
  security, documentation, quality gates and released starters. Reconcile
  log address, trusted DB binding, migration chain, connection limits and
  target TLS. Build once and scan after build authorisation.
- [ ] **SP-T08** With a named tester, temporary target, budget, expiry and
  cleanup owner, rehearse the exact digest. Check cold start, role denials,
  TLS, private RDS, tested migration and resource use. From the restricted
  external address create two synthetic accounts and separate households.
  Close setup. Complete the persistence journey below. Fix the first failure
  and repeat before broadening the trial.

**First demonstration** · Sign in, create one dog, retry with the same
operation ID and get the same ID and one record. A changed body returns 409.
Sign out, replace and drain the original task through Terraform, verify the
same digest and schema, sign in afresh and read the same list and detail.
Require 401 anonymously and 404 for the other household. Verify unlisted
methods, signup, operator and Dev paths are denied. Local tests alone cannot
complete this gate.

## Phase 3 · Two-project and recovery trials

- [ ] **SP-T09** On the authorised temporary platform admit a second fixture.
  Keep continuous probes and writes on the first. Exercise the second's
  upgrade, readiness failure, compatible rollback, interrupted and incompatible
  migrations, scaled load, throttling and isolation. Compare role access,
  release, latency, rows, cost tags and no-change plan of the first.
- [ ] **SP-T10** Exercise the [recovery procedure](technical-design.md#recovery-and-disaster-response)
  including wrong point refusal, restore of the second while the first writes,
  cutover, rollback fencing and measured recovery time and loss. Rehearse
  coordinated platform recovery separately with synthetic data. Demonstrate
  alerts, withdrawal through cached DNS, one-project retirement, retained
  copy accounting and a dedicated migration tabletop with go/no-go criteria.
  Review expiry, snapshots and removal of authorised temporary resources.

**Exit** · Independent evidence for isolation, alerts, cost, recovery and
retirement. No permanent rehearsal. Record any retained asset with reason,
owner, cost, expiry and removal procedure. Rehearse again if the digest changes.

## Phase 4 · Separately approved production and closeout

- [ ] **SP-T11** After explicit infrastructure and release scope, establish
  the shared target closed. Verify HCP and AWS identities, protected DB,
  backup freshness, alerts, approved capacity and restricted setup. After
  separate exposure approval allow only session creation, logout and dog
  create/list/detail on the approved host. Repeat the first demonstration
  outside the tailnet. Verify production identity, Dev readback and mail
  capture before and after. Withdraw and preserve data on failure.
- [ ] **SP-T12** Reconcile costs, evidence, retained resources, renewal,
  restoration drills and responder ownership. Update private DS018-AC01–05
  and platform records independently. Record implementation review, merge,
  CI, actual observations and owner acceptance. Update the catalogue only
  when the delivery conditions in the [spec](spec.md) are met.

## Verification commands for future changes

Follow the [CI source](../../.github/workflows/production-templates.yml)
and [quality contract](../../runbooks/manage-project-quality.md). These
commands describe later work. See [acceptance](acceptance.md) for what ran.

| Scope | Gates |
|---|---|
| GptClaw | Prepared Python 3.12 environment, `git diff --check`, `git diff --cached --check`, `./scripts/check-repository.sh`, `python3 -B -m unittest discover -s scripts/tests -p 'test_production_*.py'`, `python3 -B -m unittest discover -s templates/production/v1/bootstrap/tests`. Include successor suites, existing mail and pilot CI. |
| Terraform and policy | In each affected root use pinned Terraform 1.16.5, `terraform fmt -check -recursive`, `terraform init -backend=false -input=false -lockfile=readonly`, `terraform validate`, `terraform test` with reviewed mocks. Retain `python3 -B scripts/test-enrolment-aliases.py` from the root. In the policy directory use pinned OPA 1.23.3 with `opa fmt --fail --list launch.rego tests/launch_test.rego`, `opa check --strict launch.rego tests/launch_test.rego` and `opa test launch.rego tests/launch_test.rego`. Simulate prohibited writes. |
| Private pilot | Run `python3 -I -B checks/test_enrolment.py` with `GPTCLAW_CHECKOUT` set to the reviewed pin, `python3 -B -m unittest discover -s checks -p 'test_release.py'`, both Terraform roots and AWS checks. Run `python3 checks/gptclaw_quality.py verify --engine podman` and `python3 mobile/checks/gptclaw_quality.py verify --engine podman` locally, substituting Docker in isolated CI. Verify every [quality gate](technical-design.md#verification-contract) and document adaptations and missing gates for owner review. |

## Traceability

| Requirements | Tasks | Acceptance |
|---|---|---|
| SP-01, SP-09 | SP-T01, SP-T02, SP-T03, SP-T04, SP-T12 | SP-AC01, SP-AC03, SP-AC08 |
| SP-02, SP-03 | SP-T03, SP-T04, SP-T05, SP-T06, SP-T09 | SP-AC02, SP-AC03, SP-AC08 |
| SP-04, SP-06 | SP-T04, SP-T05, SP-T07, SP-T08, SP-T09, SP-T11 | SP-AC03, SP-AC05, SP-AC06 |
| SP-05, SP-07 | SP-T05, SP-T07, SP-T09, SP-T10, SP-T11 | SP-AC04, SP-AC06, SP-AC07 |
| SP-08, SP-10 | SP-T08, SP-T09, SP-T10, SP-T11, SP-T12 | SP-AC04, SP-AC05, SP-AC06, SP-AC08 |
