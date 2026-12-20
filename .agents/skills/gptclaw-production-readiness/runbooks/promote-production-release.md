# Promote a subsequent release

The release operator needs an exact target and current immutable artifact
set, approved candidate and configuration, successful [rehearsal](rehearse-production-launch.md),
numeric stop thresholds, observation window, active responder and recovery
owner. Unknown history blocks promotion. Use [first launch](launch-production.md)
only for a verified new target.

1. Compare source, scan and test results, provenance, migration fingerprint,
   deployed schema and client contracts. Confirm the same staged digests.
   Preserve the prior artifacts and route. Verify overlap capacity, current
   release health, scoped authorization and the data recovery boundary.
2. For persistent changes require a recent restore-tested backup bound to
   this target and schema generation. Test older clients. Expand the schema
   compatibly before switching callers. Defer destructive cleanup to a
   separate reviewed release. Stop on unknown migration status or an
   incompatible rollback without a viable corrective path.
3. Follow the [workflow procedure](launch-production.md) for every change.
   Deploy a second container service and target group off live routes with
   consumers, scheduled work and senders paused. Confirm current traffic
   still reaches the old version. In v1 a tester at the approved probe IP
   can check `/health` and `/ready` using the candidate's `X-Release-Slot`
   header (blue or green). Perform the full journey against the same digest
   in isolated staging. For a static site verify exact versioned files in
   staging and treat a change to the live origin as a separate cutover.
4. If candidate readiness fails, leave current traffic and worker ownership
   intact. Otherwise review a separate Terraform change to switch traffic
   and transfer worker ownership. Verify a single active consumer group,
   durable duplicate protection and no replayed sends. Keep old capacity
   available until the observation window closes.
5. Check the public journey, client compatibility, read/write integrity,
   cache behavior, alarm state and thresholds until the agreed deadline.
   Stop on breach and follow [recovery](recover-production.md) within scope.
   Drain the old service only through a reviewed change after verification.

Report old and observed digests, configuration and data generation, run IDs,
elapsed time, checks, any receipts still outstanding and the next owner
decision. Keep deployment, verification and owner acceptance separate.
