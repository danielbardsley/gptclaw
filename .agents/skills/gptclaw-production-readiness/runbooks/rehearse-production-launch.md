# Rehearse a candidate in isolated staging

The product operator and tester need the [assessment](assess-production-readiness.md),
[registration](manage-production-projects.md), synthetic accounts and data,
a controlled inbox, an externally accessible test surface and exact scope for
provisioning, sending and recovery. Agree the observation window, budgets,
abort thresholds, polling deadline and cleanup owner. Missing consent means
the affected live trial stays pending.

1. Review the source revision, frozen dependencies, tests, security scans,
   API and migration compatibility. For containers follow the build procedure
   below. Keep identical release bytes through staging and launch. For a
   static export review the exact files and checksums under `product/public`
   for Terraform publication. Omit container-only steps.
2. Follow the [workflow procedure](launch-production.md) for `staging`.
   Inspect the remote plan for separate identities, state, data, budgets and
   secret references. Verify rotation and rejection of stale access without
   printing values. Require private encrypted RDS, TLS with verification,
   scoped network access, separate migration and application roles, retention,
   deletion protection and maintenance settings where applicable.
3. On a verified new database, initialize reviewed schema and essential
   reference data only. Observe the Terraform-declared job's migration
   ledger, lock and final schema. Prove interrupted work stops safely. Test
   fresh rows, prior clients on upgrades and [restore](recover-production.md).
   Never copy preview data. Keep senders off until delivery checks are
   authorized. Restrict staging to controlled recipients.
4. Check DNS delegation, certificate chain, hostnames, renewal alarms and
   HTTPS. Probe allowed and unexpected hosts and paths. Reject debug,
   capture and admin routes. For CloudFront, verify origin isolation,
   required methods and authentication forwarding, and no shared caching of
   private responses or sensitive errors. Exercise the same URL with two
   users and anonymously. Check CORS, CSRF, authentication callbacks, links,
   rate limits and client compatibility.
5. On the reference web app, sign in externally, submit a synthetic request,
   independently observe one receipt and follow its HTTPS link. Sign in
   again and reopen the saved request. Confirm another user cannot read it.
   In development verify the same journey reaches only capture. For other
   products run their approved principal journey through the real interface.
6. For mail verify sender ownership, regional access and quotas, DKIM,
   envelope SPF and DMARC alignment. Inspect authentication results in the
   controlled inbox. Prove disallowed recipient denial, deduplicated retries,
   authenticated bounce and complaint suppression, alarms and the send stop
   switch. If replies are supported, verify a monitored mailbox round trip
   without disturbing existing MX. For app ingestion test rejected and
   accepted messages, attachment limits and deduplication.
7. Rehearse [withdrawal](recover-production.md), [upgrade](promote-production-release.md),
   failed candidate isolation, lost receipt reconciliation and data-safe
   recovery. Verify alerts reach the designated responder. Reconcile actual
   inventory and an unchanged repeat plan.

On failed checks or time limits stop progression and retain request and run
IDs. Hand over dated observations, measured limits, recovery outcomes, costs,
retained resources and unresolved owner actions. Successful staging supplies
evidence for [first launch](launch-production.md) or an upgrade. Production
requires its own approval.

## Build and hand off the v1 container

The foundation provisions the OIDC role and immutable, scanning-enabled
`build/<project>` ECR repository. Verify the `BUILD_ROLE`, `AWS_REGION`
and `REGISTRY` bindings. Match `.github/workflows/build.yml` to the
[enrolled profile](manage-production-projects.md).

- **Reviewed** requires protected `main`, a protected `build` environment
  and both image and manifest attestations. Confirm attestation support
  before dispatch. Missing support blocks this profile.
- **Sole operator** uses `workflows/operator-build.yml` and repository
  variables. The registered owner dispatches on current private `main`.
  Verify `build_run`, `repository_id`, `operator_id` and `owner_id` in the
  manifest against the original successful run and enrollment. Match the
  recorded digest in the build job. Preserve access to run and job metadata
  for promotion and rollback. Missing metadata or reruns block verification.

Dispatch once and keep the run ID. The pilot runs `./pilot/verify.sh docker`
without cloud privileges. Only the build job pushes to the isolated registry,
tagged with the full source commit. Production has pull-only access.
Incomplete scans or high or critical findings block candidate publication.
If a tag exists or a response was lost, reconcile that run and scan. Never
retag or rebuild the candidate.

Download only `candidate.json` from the successful run's
`candidate-<source commit>` artifact within 14 days. Confirm `source`,
`source_tree`, `repository`, `registry` and `digest` against the approved
inputs. The `source_tree` must match `git rev-parse HEAD:pilot` at the
release commit. Include the exact file bytes under `environments/staging/` and later
`environments/production/` in their respective reviewed changes. Keep the
original source commit distinct from the later release configuration commit.
The launch workflow must verify the manifest's provenance against the product
repository, source and build workflow before plan and apply.
