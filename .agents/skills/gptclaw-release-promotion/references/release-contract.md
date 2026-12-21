# Product-owned release contract

Map each applicable fact to reviewed product documents, interfaces and their
revision. Leave missing evidence unknown. Preparation can proceed with gaps.

| Contract fact | Evidence before dependent action |
|---|---|
| Identity | Product ID, repository, approved source and configuration revisions, version rules, launch-plan revision and release notes |
| Candidate | Immutable digests, build-to-source provenance, required tests, scans, profile evidence and isolated rehearsal of these bytes |
| Target | Account, region, environment, exact workspace, authorized workflow and observed deployment history |
| Data and delivery | Configuration digest, migration fingerprint, schema generation, backups, jobs, route and mail modes |
| Dispatch | Enrolled profile, fixed input schema, applicable gates, phase roles, exact scope for requested effects |
| Observation | Request lookup, GitHub and HCP run IDs, polling interval, deadline, terminal meanings, freshness and health criteria |
| Recovery | Prior version or verified empty baseline, withdrawal or corrective path, measured recovery limits, owner for irreversible steps |

## Establish the baseline

For an upgrade, independently observe the deployed immutable artifacts and
verify the planned candidate against the same target. Test the prior client
against schema changes. Require a compatible prior artifact or a reviewed
roll-forward procedure with its prerequisites. A missing prior version stops
the upgrade even if recovery will use a forward fix.

For first launch the product contract must support verified empty history.
Correlate target inventory with the release ledger and current service state.
Require explicit, fresh observations of no previous release, closed routes,
disabled sending, known data state and a tested method to withdraw traffic
and retain new writes. A missing field, failed lookup, empty log or ambiguous
partial deployment is insufficient. A staged candidate on this baseline
requires its own identity and gate checks before any route or mail change.

## Use the enrolled interface

Check the sanitized record for the enrolled profile. Use the product's
documented adapter or these v1 kit commands from the product root.
Never change profiles after a failed check.

- **Reviewed** uses `python3 launch.py check environments/staging/release.json`.
  Require protected `main`, independent environment approval and attestations.
  Teams and static sites use this profile.
- **Sole operator** uses `python3 launch.py check --single-operator environments/staging/release.json`.
  For a private personal container repository, verify the numeric repository
  ID, owner and operator. Confirm all workflow writers are trusted with
  repository secrets. Only the owner dispatches on current `main`. Require
  separate target and phase credentials. Omit `gates` and `evidence.attestation`.
  Match `evidence.build` to the decimal run ID of the owner's original
  successful build. Verify the application tree and digest recorded by
  that run. Missing run or job metadata and reruns block verification.

For production use `environments/production/release.json` instead. Match the
target's `launch.json`, `config.json` and `release.json` at the reviewed
commit. Verify the original `candidate.json` in
the same directory, including its build source, matching application tree,
project repository and immutable digest. Verify the container build registry
or the static file manifest for the selected profile. Check the mandatory
HCP launch policy outcome for the exact run. Keep raw plans inside HCP.
A local input check alone cannot establish these.
Match the installed `.github/workflows/launch.yml` on `main` to the
contract. Use `workflow_dispatch` with fixed `operation`, `target` (staging
or production) and the exact `request_id` in the release record. For
`plan` capture the HCP run identity. For `apply` supply that exact HCP
`run_id` on the same commit, request and target. For `observe` include it
whenever known or use the unique request lookup after a lost receipt.
Use the product's documented polling rules. Never supply shell fragments.
Public GptClaw's `foundation.yml` is reserved for separately authorized
foundation management. Keep product promotions in the private product repository.

Every production asset must pass through committed Terraform initiated by
GitHub Actions and executed remotely in HCP Terraform. Confirm the inventory,
plan freshness, expected changes, approved target, digests and exact run
before apply. Block drift, replacements outside scope and changes to another
project or the foundation. A replan needs a new review. An authorized dispatch
does not confer approval of a protected gate. Never bypass denials.

## Resume, verify and recover

On resumption or a lost receipt look up the existing GitHub run by repository,
workflow, target, operation and request ID. Reconcile its HCP run identity
before any retry. If no unique match exists, stop with unknown status. Carry
both IDs forward when available. Do not cancel a concurrent release.

Check actual deployed digests and configuration, public access and denials,
data integrity, alerts, delivery and principal journey for the agreed window.
A failed check leaves the release unaccepted. Recheck current schema, writes,
backup identity and authorization before rollback, withdrawal or correction.
Use the same protected Terraform path. Observe the recovery result and report
unresolved risks separately from submission. Never collect secrets or raw logs.
