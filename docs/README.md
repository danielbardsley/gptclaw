# GptClaw documentation

Project and feature planning documents are grouped by initiative so that each
specification stays beside its technical design and any later implementation
notes.

Platform-level handover documents live together under `docs/platform/`. They
describe direction and the candidate feature backlog, but they are not
specifications and do not authorize implementation.

For an explanation of repository directories and how their contents support the
project, see the [directory guide](repository-layout/README.md).

## Folder convention

Each initiative uses a numbered, descriptive folder:

```text
docs/
  NNN-kebab-case-name/
    spec.md
    technical-design.md
    tasks.md
```

- `spec.md` defines the outcome, scope, requirements, and acceptance criteria.
- `technical-design.md` defines the implementation architecture and maps it
  back to the specification.
- `tasks.md` provides the dependency-ordered implementation checklist and
  acceptance gates.
- Additional supporting documents may be added to the same initiative folder
  when needed.
- Cross-references within an initiative use relative links.
- New specifications and designs must not be placed in separate top-level
  `specs` or `docs/design` folders.

## Architecture decisions

[Decision index](./decisions/README.md) records durable choices, scope and owner
dispositions independently of feature implementation status.

## Initiatives

- **Platform direction:**
  [Architecture](./platform/architecture.md) ·
  [Feature catalogue](./platform/features.md) ·
  [General sequence](./platform/sequence.md) ·
  [Mobile delivery sequence](./platform/sequence-mobile.md)

- **001 — Bootstrap the remote development host:**
  [Specification](./001-bootstrap-remote-development-host/spec.md) ·
  [Technical design](./001-bootstrap-remote-development-host/technical-design.md) ·
  [Tasks](./001-bootstrap-remote-development-host/tasks.md)

- **002 - Automated EBS snapshots (RES-001):**
  [Specification](./002-automated-ebs-snapshots/spec.md) ·
  [Technical design](./002-automated-ebs-snapshots/technical-design.md) ·
  [Tasks](./002-automated-ebs-snapshots/tasks.md) ·
  [Acceptance](./002-automated-ebs-snapshots/acceptance.md)

- **003 - Reviewed host AGENTS.md (AGT-001):**
  [Specification](./003-reviewed-host-agents/spec.md) ·
  [Technical design](./003-reviewed-host-agents/technical-design.md) ·
  [Tasks](./003-reviewed-host-agents/tasks.md)

- **004 - Repository AGENTS.md template (AGT-002):**
  [Specification](./004-repository-agents-template/spec.md) ·
  [Technical design](./004-repository-agents-template/technical-design.md) ·
  [Tasks](./004-repository-agents-template/tasks.md) ·
  [Acceptance status](./004-repository-agents-template/acceptance.md)

- **005 - Nested guidance pattern (AGT-003):**
  [Specification](./005-nested-guidance-pattern/spec.md) ·
  [Technical design](./005-nested-guidance-pattern/technical-design.md) ·
  [Tasks](./005-nested-guidance-pattern/tasks.md) ·
  [Acceptance status](./005-nested-guidance-pattern/acceptance.md)

- **006 - Specification skill (AGT-004):**
  [Specification](./006-specification-skill/spec.md) ·
  [Technical design](./006-specification-skill/technical-design.md) ·
  [Tasks](./006-specification-skill/tasks.md) ·
  [Acceptance status](./006-specification-skill/acceptance.md)

- **007 - Project bootstrap skill (AGT-005):**
  [Specification](./007-project-bootstrap-skill/spec.md) ·
  [Technical design](./007-project-bootstrap-skill/technical-design.md) ·
  [Tasks](./007-project-bootstrap-skill/tasks.md) ·
  [Acceptance status](./007-project-bootstrap-skill/acceptance.md)

- **008 - Runtime-operation skill (AGT-006):**
  [Specification](./008-runtime-operation-skill/spec.md) ·
  [Technical design](./008-runtime-operation-skill/technical-design.md) ·
  [Tasks](./008-runtime-operation-skill/tasks.md) ·
  [Acceptance](./008-runtime-operation-skill/acceptance.md)

- **009 - Release and production-promotion skill (AGT-007):**
  [Specification](./009-release-promotion-skill/spec.md) ·
  [Technical design](./009-release-promotion-skill/technical-design.md) ·
  [Tasks](./009-release-promotion-skill/tasks.md) ·
  [Acceptance](./009-release-promotion-skill/acceptance.md)

- **010 - Session handover generator (AGT-008):**
  [Specification](./010-session-handover-generator/spec.md) ·
  [Technical design](./010-session-handover-generator/technical-design.md) ·
  [Tasks](./010-session-handover-generator/tasks.md) ·
  [Acceptance](./010-session-handover-generator/acceptance.md)

- **011 - Architecture decision records (AGT-009):**
  [Specification](./011-architecture-decision-records/spec.md) ·
  [Technical design](./011-architecture-decision-records/technical-design.md) ·
  [Tasks](./011-architecture-decision-records/tasks.md) ·
  [Acceptance](./011-architecture-decision-records/acceptance.md)

- **012 - Context validation (AGT-010):**
  [Specification](./012-context-validation/spec.md) ·
  [Technical design](./012-context-validation/technical-design.md) ·
  [Tasks](./012-context-validation/tasks.md) ·
  [Acceptance](./012-context-validation/acceptance.md)

- **013 - Versioned project manifest (PRJ-001):**
  [Specification](./013-versioned-project-manifest/spec.md) ·
  [Technical design](./013-versioned-project-manifest/technical-design.md) ·
  [Tasks](./013-versioned-project-manifest/tasks.md) ·
  [Acceptance](./013-versioned-project-manifest/acceptance.md)

- **014 - Rootless container toolchain (SYS-001):**
  [Specification](./014-rootless-container-toolchain/spec.md) ·
  [Technical design](./014-rootless-container-toolchain/technical-design.md) ·
  [Tasks](./014-rootless-container-toolchain/tasks.md) ·
  [Acceptance status](./014-rootless-container-toolchain/acceptance.md)

- **015 - Host tool profile (SYS-004):**
  [Specification](./015-host-tool-profile/spec.md) ·
  [Technical design](./015-host-tool-profile/technical-design.md) ·
  [Tasks](./015-host-tool-profile/tasks.md) ·
  [Acceptance status](./015-host-tool-profile/acceptance.md)

- **016 — Automatic Tailscale enrollment:**
  [Specification](./016-tailscale-workload-identity/spec.md) ·
  [Technical design](./016-tailscale-workload-identity/technical-design.md) ·
  [Tasks](./016-tailscale-workload-identity/tasks.md) ·
  [Acceptance](./016-tailscale-workload-identity/acceptance.md)

- **018 — First private application workflow (desktop Hello World, then repeatable apps):**
  [Specification](./018-first-private-application/spec.md) ·
  [Technical design](./018-first-private-application/technical-design.md) ·
  [Tasks](./018-first-private-application/tasks.md) ·
  [Acceptance](./018-first-private-application/acceptance.md)

- **019 — Project dependency policy (SYS-003), initial pnpm adapter delivered:**
  [Specification](./019-project-dependency-policy/spec.md) ·
  [Technical design](./019-project-dependency-policy/technical-design.md) ·
  [Tasks](./019-project-dependency-policy/tasks.md) ·
  [Acceptance](./019-project-dependency-policy/acceptance.md)

- **020 — Pinned language toolchains (SYS-002), initial web slice delivered:**
  [Specification](./020-pinned-language-toolchains/spec.md) ·
  [Technical design](./020-pinned-language-toolchains/technical-design.md) ·
  [Tasks](./020-pinned-language-toolchains/tasks.md) ·
  [Acceptance](./020-pinned-language-toolchains/acceptance.md)

- **021 — Versioned template catalogue (PRJ-003), initial web entry delivered:**
  [Specification](./021-template-catalogue/spec.md) ·
  [Technical design](./021-template-catalogue/technical-design.md) ·
  [Tasks](./021-template-catalogue/tasks.md) ·
  [Acceptance status](./021-template-catalogue/acceptance.md)

- **022 — New GitHub repository automation (PRJ-004), initial slice delivered:**
  [Specification](./022-github-repository-automation/spec.md) ·
  [Technical design](./022-github-repository-automation/technical-design.md) ·
  [Tasks](./022-github-repository-automation/tasks.md) ·
  [Acceptance status](./022-github-repository-automation/acceptance.md)

- **023 — Repository credential broker (PRJ-005), approved All repositories slice delivered:**
  [Specification](./023-repository-credential-broker/spec.md) ·
  [Technical design](./023-repository-credential-broker/technical-design.md) ·
  [Tasks](./023-repository-credential-broker/tasks.md) ·
  [Acceptance status](./023-repository-credential-broker/acceptance.md)

- **024 — Python FastAPI template (TPL-003), initial standalone API slice delivered:**
  [Specification](./024-python-fastapi-template/spec.md) ·
  [Technical design](./024-python-fastapi-template/technical-design.md) ·
  [Tasks](./024-python-fastapi-template/tasks.md) ·
  [Python standards](./024-python-fastapi-template/python-standards.md) ·
  [Acceptance](./024-python-fastapi-template/acceptance.md)

- **025 — Multi-service projects (RUN-006), initial two-service slice delivered:**
  [Specification](./025-multi-service-projects/spec.md) ·
  [Technical design](./025-multi-service-projects/technical-design.md) ·
  [Tasks](./025-multi-service-projects/tasks.md) ·
  [Acceptance](./025-multi-service-projects/acceptance.md)

- **026 — Development database lifecycle (RUN-011), initial development slice delivered:**
  [Specification](026-development-databases/spec.md) ·
  [Technical design](026-development-databases/technical-design.md) ·
  [Tasks](026-development-databases/tasks.md)

- **027 — Dashboard project inventory (DSH-001), delivered and accepted:**
  [Specification](027-dashboard-project-inventory/spec.md) ·
  [Technical design](027-dashboard-project-inventory/technical-design.md) ·
  [Tasks](027-dashboard-project-inventory/tasks.md) · [Acceptance](027-dashboard-project-inventory/acceptance.md)

- **028 — Dashboard live service status (DSH-002), delivered and accepted:**
  [Specification](028-dashboard-live-service-status/spec.md) ·
  [Technical design](028-dashboard-live-service-status/technical-design.md) ·
  [Tasks](028-dashboard-live-service-status/tasks.md) · [Acceptance](028-dashboard-live-service-status/acceptance.md)

- **029 — Dashboard project links (DSH-003), delivered and accepted:**
  [Specification](029-dashboard-project-links/spec.md) ·
  [Technical design](029-dashboard-project-links/technical-design.md) ·
  [Tasks](029-dashboard-project-links/tasks.md) · [Acceptance](029-dashboard-project-links/acceptance.md)


- **030 — Dashboard visual refinement (DSH-015), implementation in review:**
  [Specification](030-dashboard-visual-refinement/spec.md) ·
  [Technical design](030-dashboard-visual-refinement/technical-design.md) ·
  [Tasks](030-dashboard-visual-refinement/tasks.md) ·
  [Acceptance](030-dashboard-visual-refinement/acceptance.md) ·
  [Reference brief](030-dashboard-visual-refinement/reference.md)

- **031 — Repeatable Expo / React Native project creation (MOB-001), delivered:**
  [Specification](031-expo-project-creation/spec.md) ·
  [Technical design](031-expo-project-creation/technical-design.md) ·
  [Tasks](031-expo-project-creation/tasks.md) ·
  [Acceptance](031-expo-project-creation/acceptance.md)

- **032 — Branch and worktree policy (PRJ-006), delivered and accepted:**
  [Specification](032-branch-worktree-policy/spec.md) ·
  [Technical design](032-branch-worktree-policy/technical-design.md) ·
  [Tasks](032-branch-worktree-policy/tasks.md) ·
  [Acceptance status](032-branch-worktree-policy/acceptance.md)

- **033 — Owned private Metro sessions (MOB-002), Delivered (Android-first):**
  [Specification](033-private-metro-sessions/spec.md) ·
  [Technical design](033-private-metro-sessions/technical-design.md) ·
  [Tasks](033-private-metro-sessions/tasks.md) ·
  [Acceptance tracking](033-private-metro-sessions/acceptance.md)

- **034 — Compatible Expo Go workflow (MOB-003), Delivered (Android-first):**
  [Specification](034-expo-go-workflow/spec.md) ·
  [Technical design](034-expo-go-workflow/technical-design.md) ·
  [Tasks](034-expo-go-workflow/tasks.md) ·
  [Acceptance tracking](034-expo-go-workflow/acceptance.md)

- **035 — TypeScript API template (TPL-002), initial stateless slice delivered and accepted:**
  [Specification](035-typescript-api-template/spec.md) ·
  [Technical design](035-typescript-api-template/technical-design.md) ·
  [Tasks](035-typescript-api-template/tasks.md) ·
  [Acceptance](035-typescript-api-template/acceptance.md)

- **036 — Mobile Python backend integration (MOB-010), Android-first slice delivered; owner accepted with waivers:**
  [Specification](036-mobile-python-backend/spec.md) ·
  [Technical design](036-mobile-python-backend/technical-design.md) ·
  [Tasks](036-mobile-python-backend/tasks.md) ·
  [Acceptance](036-mobile-python-backend/acceptance.md) ·
  [Owner closeout](036-mobile-python-backend/closeout-2026-10-21.md)

- **037 — Dashboard constrained controls (DSH-009), delivered and accepted:**
  [Specification](037-dashboard-constrained-controls/spec.md) ·
  [Technical design](037-dashboard-constrained-controls/technical-design.md) ·
  [Tasks](037-dashboard-constrained-controls/tasks.md) ·
  [Visual reference](037-dashboard-constrained-controls/reference.md) ·
  [Acceptance tracking](037-dashboard-constrained-controls/acceptance.md)

- **038 — Static site template (TPL-005), delivered and accepted:**
  [Specification](038-static-site-template/spec.md) ·
  [Technical design](038-static-site-template/technical-design.md) ·
  [Tasks](038-static-site-template/tasks.md) ·
  [Acceptance tracking](038-static-site-template/acceptance.md)

## Quality initiatives — implemented; task records complete

These initiatives cover QLT-001–QLT-010. [PR #95](https://github.com/danielbardsley/gptclaw/pull/95)
merged on 2026-10-21; the project owner requested closure of all task records.
Remaining acceptance criteria stay visible in each acceptance record; deployment
remains separate. See the
[quality runbook](../runbooks/manage-project-quality.md) for actual interfaces.
Start with the shared command/CI contracts (QLT-001/002), then expand the existing
template checks (QLT-009) alongside smoke and contract checks (QLT-004/008).
Dependency, migration, accessibility and performance gates build on those
interfaces; existing accepted slices remain valid. QLT-010 stays optional.

- **039 — Standard quality commands (QLT-001), Implemented; tasks complete:**
  [Specification](039-standard-quality-commands/spec.md) ·
  [Technical design](039-standard-quality-commands/technical-design.md) ·
  [Tasks](039-standard-quality-commands/tasks.md)

- **040 — Pull-request workflow template (QLT-002), Implemented; tasks complete:**
  [Specification](040-pull-request-workflow-template/spec.md) ·
  [Technical design](040-pull-request-workflow-template/technical-design.md) ·
  [Tasks](040-pull-request-workflow-template/tasks.md)

- **041 — Dependency automation (QLT-003), Implemented; tasks complete:**
  [Specification](041-application-dependency-automation/spec.md) ·
  [Technical design](041-application-dependency-automation/technical-design.md) ·
  [Tasks](041-application-dependency-automation/tasks.md)

- **042 — Preview smoke tests (QLT-004), Implemented; tasks complete:**
  [Specification](042-private-preview-smoke-tests/spec.md) ·
  [Technical design](042-private-preview-smoke-tests/technical-design.md) ·
  [Tasks](042-private-preview-smoke-tests/tasks.md)

- **043 — Accessibility baseline (QLT-005), Implemented; tasks complete:**
  [Specification](043-accessibility-baseline/spec.md) ·
  [Technical design](043-accessibility-baseline/technical-design.md) ·
  [Tasks](043-accessibility-baseline/tasks.md)

- **044 — Performance budgets (QLT-006), Implemented; tasks complete:**
  [Specification](044-performance-budgets/spec.md) ·
  [Technical design](044-performance-budgets/technical-design.md) ·
  [Tasks](044-performance-budgets/tasks.md)

- **045 — Database migration gates (QLT-007), Implemented; tasks complete:**
  [Specification](045-database-migration-gates/spec.md) ·
  [Technical design](045-database-migration-gates/technical-design.md) ·
  [Tasks](045-database-migration-gates/tasks.md)

- **046 — Contract and API documentation (QLT-008), Implemented; tasks complete:**
  [Specification](046-api-contracts-and-documentation/spec.md) ·
  [Technical design](046-api-contracts-and-documentation/technical-design.md) ·
  [Tasks](046-api-contracts-and-documentation/tasks.md)

- **047 — Golden-template tests (QLT-009), Implemented; tasks complete:**
  [Specification](047-golden-template-tests/spec.md) ·
  [Technical design](047-golden-template-tests/technical-design.md) ·
  [Tasks](047-golden-template-tests/tasks.md)

- **048 — Release notes and changelog (QLT-010), Implemented; tasks complete (optional):**
  [Specification](048-release-notes-and-changelog/spec.md) ·
  [Technical design](048-release-notes-and-changelog/technical-design.md) ·
  [Tasks](048-release-notes-and-changelog/tasks.md)

- **049 — Android development builds (MOB-004), implementation in progress:**
  [Specification](049-mobile-development-builds/spec.md) ·
  [Technical design](049-mobile-development-builds/technical-design.md) ·
  [Tasks](049-mobile-development-builds/tasks.md) ·
  [Acceptance tracking](049-mobile-development-builds/acceptance.md) ·
  [Security disposition](049-mobile-development-builds/security-review.md)

- **050 — Project standards inheritance, implementation in review:**
  [Specification](050-project-standards-inheritance/spec.md) ·
  [Design](050-project-standards-inheritance/technical-design.md) ·
  [Tasks](050-project-standards-inheritance/tasks.md)

## Private Android testing

- **051 — Dedicated Android emulator runner, implementation authorized:**
  [Specification](051-android-emulator-runner/spec.md) ·
  [Design](051-android-emulator-runner/technical-design.md) ·
  [Tasks](051-android-emulator-runner/tasks.md) ·
  [Connect from forge-dev](../runbooks/android-emulator-runner.md#connect-and-verify)

- **053 — Start the Android EC2 instance without running the build (OPS-005), live verification pending:**
  [Specification](053-android-runner-start/spec.md) ·
  [Technical design and pipeline analysis](053-android-runner-start/technical-design.md) ·
  [Tasks](053-android-runner-start/tasks.md)

## Project delivery

- **052 — Project skills and working application journeys (AGT-011), implementation in review:**
  [Specification](052-project-journey-skills/spec.md) ·
  [Technical design](052-project-journey-skills/technical-design.md) ·
  [Tasks](052-project-journey-skills/tasks.md)

- **054 — Taking a private application to production (In review):**
  [Specification](054-production-launch/spec.md) ·
  [Technical design](054-production-launch/technical-design.md) ·
  [Tasks](054-production-launch/tasks.md) ·
  [Launch kit](../templates/production/v1/README.md) ·
  [Verification and open trials](054-production-launch/acceptance.md)

- **055 — Ongoing deployment access and first production project (implementation in review):**
  [Specification](055-project-enrolment/spec.md) ·
  [Technical design](055-project-enrolment/technical-design.md) ·
  [Tasks](055-project-enrolment/tasks.md) ·
  [Registration](../runbooks/register-production-project.md) ·
  [Deployment](../runbooks/deploy-enrolled-project.md) ·
  [Evidence](055-project-enrolment/acceptance.md)

- **056 — Shared AWS production for small applications (PRD-014, Draft):**
  [Specification](056-shared-production/spec.md) ·
  [Technical design](056-shared-production/technical-design.md) ·
  [Monthly costs](056-shared-production/technical-design.md#monthly-aws-costs) ·
  [Tasks](056-shared-production/tasks.md) ·
  [Acceptance tracking](056-shared-production/acceptance.md)

## Android application evidence

[Fieldnotes build and preview evidence](049-android-installable-builds/acceptance.md) covers the October pilot. Its [build plan](049-android-installable-builds/spec.md)
shares the original 049 number with the separate platform development-build initiative.

## Template maintenance

- **051 — Template CI security repair, implementation in progress:**
  [Specification](051-template-ci-security-repair/spec.md) ·
  [Design](051-template-ci-security-repair/technical-design.md) ·
  [Tasks](051-template-ci-security-repair/tasks.md)

## Current application milestone

[SPEC-018](018-first-private-application/acceptance.md) is merged in
[PR #40](https://github.com/danielbardsley/gptclaw/pull/40) and running on EC2.
Both independent apps are confirmed from Daniel's desktop. The shared private
Serve prefix routes subsequently started apps without per-app operator commands.
Desktop automatic source-update and managed first-app cleanup/source-retention
checks passed. Provider 1.0.1 and the resulting repair/evidence are merged in
[PR #43](https://github.com/danielbardsley/gptclaw/pull/43). This initial workflow
is Delivered. Use the [app runbook](../runbooks/manage-private-apps.md) for
operations; wider roadmap capabilities remain separate.
