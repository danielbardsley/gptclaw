# TASKS-015: Host Tool Profile

- **Status:** Deployed; remaining acceptance pending
- **Owner:** Daniel
- **Last updated:** 2026-12-20 (America/New_York)
- **Specification:** [SPEC-015](spec.md)
- **Design:** [TDD-015](technical-design.md)

## Planning and decisions

- [x] T-000: Inspect catalogue, architecture, committed bootstrap and SYS-001
  boundary; draft specification/design/tasks and link the initiative.
  Evidence: source links and migration inventory in TDD-015.
- [x] T-001: Daniel reviews scope and the proposed distribution-maintained policy,
  then explicitly authorizes implementation. Recorded: “Implement SYS-004”,
  October 1, 2026 (America/New_York).
- [x] T-002: Inventory every intentional bootstrap tool and consumer; inspect only
  necessary non-secret installed metadata. Select adapter/source/version and
  verification policy per component using authoritative documentation. Resolve
  exact artifact availability or present channel exceptions with owner, reason,
  expiry and removal plan for Daniel's decision. Resolve SYS-001 integration order
  against actual merged code. Daniel approved the five existing channels through
  November 1, 2026; profile entries and runbook record ownership/removal. SYS-001
  remains a plan and installs no tools in this change.
  (HTP-001, HTP-002, HTP-005; AC-001, AC-002, AC-005)

## Implementation, after the relevant decisions

- [x] T-003: Add the versioned profile, strict schema/reference and offline
  validator. Reject unknown fields/versions, duplicate keys/IDs, unsupported
  methods/identities, unsafe arguments and conflicting package ownership before
  side effects. Preserve a single authoritative desired package list.
  (HTP-001–HTP-003; AC-001–AC-003)
- [x] T-004: Integrate fixed adapters, profile rendering/provenance, bounded checks
  and atomic sanitized receipt into existing bootstrap phases. Preserve required
  base-image parser readiness, user identities, completion gating, policy installer
  and host protections. No local installation or deployment.
  (HTP-003–HTP-005; AC-003–AC-005)
- [x] T-005: Add isolated tests for validation, injection attempts, failed sources,
  integrity/version failures, conflicts, repeated attempts, stale/partial receipts,
  retirement and phase ordering. Verify HCP upload coverage and rendered payload
  size. Run repository checks in the prepared manifest environment, shell syntax
  for changed scripts, both Git diff checks and pinned Terraform format/validate/
  test, initializing backend-free only if needed. Local checks passed; CI is
  recorded separately in acceptance.md and reviewed at T-006.
  (HTP-001–HTP-005; AC-001–AC-005)

## Review, deployment and acceptance

- [ ] T-006: Write the tool addition/update/retirement and receipt runbook, link
  recovery steps, and document rollback availability limits. Review implementation
  PR and CI before merge. Obtain Daniel's concrete deployment window/scope approval
  after reviewing the protected plan and recovery point; quiesce writes and deploy
  only through GitHub Actions/HCP Terraform. Verify persistent data and access.
  (HTP-005–HTP-007; AC-005–AC-007)
- [ ] T-007: Verify all required tools and receipt provenance on the replacement
  host; create `acceptance.md` with exact revision, sanitized evidence, source-policy
  decisions, CI/deployment links and every criterion's disposition. Distinguish
  local tests, actual host results and rollback review from an executed drill.
  Obtain Daniel's acceptance and mark SYS-004 Delivered only after merged
  implementation and passing required criteria. (HTP-004, HTP-007; AC-004, AC-007)

## Current handover

Implementation, runbook and bootstrap repairs are merged and deployed. The
replacement host has successful matching receipts for all 26 tool components;
current versions/apt inventory and forge AWS CLI usability were inspected on
October 9. Storage identity/ownership match and Daniel confirmed independent SSM
access. See [acceptance.md](acceptance.md) for attributed evidence.

T-006/T-007 remain open for complete protected-deployment/recovery reconciliation
and Daniel's final acceptance, not initial merge or package installation. The
five source-channel exceptions still expire November 1. No extension or new
replacement is authorized by this handover update.

- [ ] T-008: Close evidence for the merged/deployed absent-dpkg-record repair:
  regression/CI and successful replacement receipts exist. Correlate the current
  protected run/revision and remaining original acceptance requirements; do not
  repeat deployment merely to clear the task.

## December 11, 2026 temporary approval (HTP-002 / AC-002)

The project owner approved retaining the five existing channels for SSM,
AWS CLI, Tailscale, CloudWatch Agent and Codex from December 11 through
December 18, 2026, inclusive in America/New_York. The earlier approval
expired November 1. This decision supports Android runner access recovery
through the shared protected workflow. Scope is limited to the existing
sources and adapters. No host installation or replacement is authorized.

- [x] Record the five decisions in the profile and [runbook](../../runbooks/manage-host-tools.md#temporary-existing-channel-exceptions)
  and test the approval dates and refusal outside the window.
- [x] Let the former approvals expire on December 18. The old profile blocked
  further runs from December 19. No extension was granted.

## December 20 source repair for HTP-002 and AC-002

- [x] Replace the SSM installer with an AMI prerequisite and verified snap.
  Pin the four downloaded tools and verify vendor evidence and installed versions.
- [x] Reject channel waivers, unapproved sources, changed artifacts and
  conflicting installations. Update the runbook and [local evidence](acceptance.md).
- [ ] Confirm the repository workflows on the reviewed revision. Keep any future
  replacement and access verification under T-006 and T-007.
