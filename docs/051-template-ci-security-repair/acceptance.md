# SPEC-051 acceptance evidence

Owner: project owner. Status: verification in progress.

Observed baseline: merged main ea8d126, quality run 40431307949 and private
application run 40431307835 failed. The same workflow families failed before
standards inheritance on 89094b9. Terraform checks passed.

Implemented: ten new 1.2.0 successors, exact retirement ledger and successor
validation, patched default Next.js, current integration selections and bounded
redacted generated-workflow diagnostics. No existing project, installed provider,
mobile SDK/toolchain profile, historical release or advisory waiver is changed.

Local evidence so far:

- 27 quality/matrix tests and 2 diagnostic regressions passed.
- Exact override trial: mobile audit reports 0 high/critical and 2 moderate;
  frozen install, SDK check and both iOS/Android exports passed in the pinned
  GptClaw Node/pnpm container. Direct SDK/native pins remained unchanged.
- Python locks updated filelock 4.1.1 to 4.2.4 and virtualenv 21.14.6 to 21.15.0.
  Next.js successors pin 16.4.1. Full frozen quality/CI results remain pending.
- Baseline release immutability and complete Git-index copy inventories passed.

CI-001: pending full generated quality/audits; local mobile compatibility passed.
CI-002: local ledger negative tests and historical immutability passed; complete
exact-release generation and CI metadata still running.
CI-003: diagnostic regression passed; private integration and defect-rejection CI
pending. No physical-device, managed runtime, provider rollout or project adoption
is claimed. Full repository gate and final diff checks remain pending.

The exact mobile security overrides, Zod major compatibility obligation and
single package-age disposition are recorded in [the design](technical-design.md).

## December follow-up on [PR #135](https://github.com/danielbardsley/gptclaw/pull/135)

At `623aefc` all 16 [active matrix jobs](https://github.com/danielbardsley/gptclaw/actions/runs/50677689847)
and seven [private application jobs](https://github.com/danielbardsley/gptclaw/actions/runs/50677689753)
failed dependency audits. See the [repair design](technical-design.md) for
the successor versions and the Expo compatibility patch.

Local evidence for 1.2.1 on December 20, 2026 follows.

- Frozen restores and audits passed in pinned containers. Both distinct Python
  graphs had no reported vulnerabilities. All nine pnpm projects had zero high
  or critical findings. The five non-mobile projects each reported ten moderate
  findings, with four low findings on Fastify. Each Expo project reported six
  moderate findings. No advisory exceptions were added.
- All four Expo security test suites passed, including encoded query parameter
  round trips. Dependency policy accepted the exact locks and rejected a
  changed or missing patch. The synthetic native archive and Metro copy checks
  passed. These tests used no live build service or devices.
- All 50 catalogue entries passed integrity and Git index checks against
  `748c24d`. The 29 quality tests, 2 diagnostics tests, 51 Metro session tests
  and 22 retention tests passed. Full remote generation, private integration
  and matrix outcomes belong to the current PR checks. The local static export
  stopped during trace collection under load, before its link checks.

The separate [host profile check](https://github.com/danielbardsley/gptclaw/actions/runs/50677690010/job/156375964499)
reports expired channel approvals for SSM, AWS CLI, Tailscale, CloudWatch and
Codex as of December 18. The follow-up [host source repair](../015-host-tool-profile/acceptance.md)
removes those exceptions without a deployment or application migration.

On `4f8418e`, all 12 [quality matrix jobs](https://github.com/danielbardsley/gptclaw/actions/runs/50684350888),
eight [private application jobs](https://github.com/danielbardsley/gptclaw/actions/runs/50684350869)
and the [dashboard](https://github.com/danielbardsley/gptclaw/actions/runs/50684350877)
passed. This includes the static export and browser checks.

### Catalogue and mobile packaging checks

On `fabf8a7`, GitHub Actions passed the [exact release generation and immutability job](https://github.com/danielbardsley/gptclaw/actions/runs/50684044996/job/156395935486)
and all three [production template jobs](https://github.com/danielbardsley/gptclaw/actions/runs/50684045123).
The dashboard preloader rejected the expanded catalogue at its 64 MiB limit.
The cache now stores one immutable byte string per distinct payload and
rechecks every file path. The local catalogue measured 2,542 inputs,
68,932,888 bytes in total and 7,932,781 distinct bytes. All 14 dashboard
read tests and 11 collector tests passed, including byte changes at a
duplicate path and rejection of excess distinct bytes.

Both development-client starters include the decoder patch in the EAS file
list. The local native archive regression and the complete baseline integrity
check passed again. The Expo development tests passed on retry after a local
timeout, and an Android bundle exported successfully. The FastAPI PostgreSQL
fixture also passed migration, restore and restart checks.

## Parser repair · 26 December 2026

The 1.2.1 static and two distinct Expo lock graphs each reproduced one
high finding, [GHSA-wp8c-jm64-5g84](https://github.com/advisories/GHSA-wp8c-jm64-5g84).
With parse5 8.1.1 each audit reported zero high and zero critical findings.
The static graph reported ten moderate findings and each Expo graph
reported five. The existing high and critical threshold remains in force.

The Expo frozen restore, formatting and four Node tests passed locally,
including the round trip through Jest Expo and jsdom. The preceding
[template job](https://github.com/danielbardsley/gptclaw/actions/runs/50954946539)
took 24m40s of the 25-minute allowance. Its timeout is now 35 minutes to
accommodate the larger catalogue. The same tests and thresholds apply.

Baseline release immutability passed against `9915c08`. All 29 quality
tests passed, including explicit retirement and successor routing.
See [PR #143](https://github.com/danielbardsley/gptclaw/pull/143) for
the generated verification results. No installed provider was changed.

## 1 January 2027 · Expo 1.2.3

[The failing matrix](https://github.com/danielbardsley/gptclaw/actions/runs/53145825131)
and [private application jobs](https://github.com/danielbardsley/gptclaw/actions/runs/53145825164)
exercised the old Expo 1.2.2 releases. A local audit found eight high
findings across node-forge and js-yaml. Both distinct successor lockfiles
passed frozen lock validation with scripts disabled in the pinned Node
24.21.0 and pnpm 12.10.1 container. Each security check reported one low,
six moderate, zero high and zero critical findings with no exceptions.
The baseline catalogue comparison, focused dependency tests, 29 quality tests
and two diagnostic tests passed. Full generated and integration outcomes
belong to the final PR checks. No installed provider or existing app changed.
