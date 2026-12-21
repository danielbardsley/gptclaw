# Product-owned release contract

Map each applicable fact to reviewed product documents, interfaces and their
revision. Leave missing evidence unknown. Preparation can proceed with gaps.

| Contract fact | Evidence before dependent action |
|---|---|
| Identity | Product ID, repository, approved source and configuration revisions, version rules, launch-plan revision and release notes |
| Candidate | Immutable digests, build-to-source provenance, required tests, scans, attestation and isolated rehearsal of these bytes |
| Target | Account, region, environment, exact workspace, authorized workflow and observed deployment history |
| Data and delivery | Configuration digest, migration fingerprint, schema generation, backups, jobs, route and mail modes |
| Dispatch | Fixed input schema, branch and environment gates, phase roles, exact scope for requested effects |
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

## Use the protected interface

Use the reviewed v1 kit in the product root against the sanitized record.
For staging run `python3 launch.py check environments/staging/release.json`.
For production use `environments/production/release.json` instead. Match the
target's `launch.json`, `config.json` and `release.json` at the reviewed
commit. Verify the original attested `candidate.json` in
the same directory, including its build source, matching application tree,
project repository and immutable digest. Verify the container build registry
or the static file manifest for the selected profile. Check the mandatory
HCP launch policy outcome for the exact run. Keep raw plans inside HCP.
A local input check alone cannot establish these.
Match the actual protected `.github/workflows/launch.yml` on `main` to the
contract. Use `workflow_dispatch` with fixed `operation`, `target` (staging
or production) and the exact `request_id` in the release record. For
`plan` capture the HCP run identity. For `apply` supply that exact HCP
`run_id`. For `observe` include it whenever known or use the unique request
lookup after a lost receipt. Use the product's
documented correlation and polling rules. Never supply shell fragments.
Foundation registration needs its own management authority and workflow.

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
