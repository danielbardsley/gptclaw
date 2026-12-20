# Optional monitored replies and incoming mail

Use this checklist during product assessment when the development inbox
simulates support replies or application ingestion. The receipt pilot sends
outbound mail only. Keep these examples outside its image. They have no
provider integration, network access or authority to change a mailbox.

The project owner records each selected flow, accountable operator, provider,
region, approved addresses and domains, permitted senders and recipients,
retention, alert destination, maximum delivery delay and test window in the
launch plan. If a flow is omitted, record why. A selected flow remains blocked
until the following checks pass for the actual product and environment.

## Before either trial

- [ ] Map the mailbox, alias, identity, delegated domain, DNS records,
  receipt rules, access policies, encrypted storage, quarantine, event
  destination, alarm and lifecycle settings in use to their Terraform
  addresses, responsible workspace and protected workflow. Check existing
  shared resources for evidence of creation through the authorized path.
  Stop if provider support or ownership is missing.
- [ ] Review the planned change and previous MX, routing, TTL and sender
  authentication records. Check that neighboring domains, other products
  and existing support mail stay intact. Scope staging to consented test
  inboxes with synthetic data. Keep capture, development queues, credentials
  and logs separate.
- [ ] Agree on stop conditions and an owner for recovery. Apply the
  reviewed change only through GitHub Actions and the approved HCP Terraform
  run. Leave customer delivery off until approved for that exact scope.

## A person answers a reply

- [ ] Name the mailbox owner and backup responder, access group, review
  cadence, response target, retention and escalation path. Verify the
  product's sender identity and explicit Reply-To. Confirm an unauthorized
  operator cannot inspect messages or send as that identity.
- [ ] Receive the product message in the controlled inbox. Reply normally,
  confirm it arrives at the intended monitored address, then have an
  authorized responder answer the same conversation. Verify the response
  arrives at the approved test address within the agreed time. Confirm
  automatic forwarding, unauthorized aliases and unapproved recipients
  remain blocked. No reply may use an untrusted header to select its target.

## The application receives mail

- [ ] Use a dedicated receiving subdomain and an exact envelope recipient.
  Verify the provider's authenticated transport or signature and freshness,
  source account and resource, project and environment before trusting
  metadata. Reject unsigned events, unrelated tenants, unexpected recipients
  and forged claims. Authenticate the human independently before any
  customer action. The visible From address grants no authority.
- [ ] Limit size before parsing. Isolate raw mail, headers, links and
  attachments. Quarantine unknown scan results, disallowed types and
  unexpected attachments. Verify retention and access separately for the
  quarantine. Avoid executing mail content or automatic replies.
- [ ] Reserve a durable message key scoped to the source, product,
  environment and recipient before processing. Store an integrity fingerprint
  and reconcile a conflicting redelivery. Submit one accepted synthetic
  message, its duplicate and rejected cases. Observe one application effect
  after a restart and zero effects for denied and quarantined cases.

## Stop, recover and hand over

On a wrong recipient, missing message beyond the test window, unexpected DNS
change, duplicate effect, unauthenticated acceptance or missing alarm, stop
the trial. Use the authorized workflow to withdraw the affected route, stop
sending and pause processing. Preserve evidence and isolate pending events.
Restore prior routing within approved scope, wait for propagation and check
unaffected mailboxes. Reconcile before any retry. Keep the affected flow
closed if the outcome is unknown.

Record the approved scope, build, workflow and HCP run links, timestamps,
counts by outcome, neighboring health, open actions and responsible operator.
Keep addresses, content, links, message identifiers, credentials and raw
events out of evidence. Separate these observations from owner acceptance.

## Offline fixture

Run from the GptClaw repository root with Python 3.12.

```sh
python3 -B -m unittest discover -s templates/production/v1/mail
```

[Review model](review.py) and [scenarios](test_mail_routes.py) use reserved
synthetic domains, injected authentication doubles, a 64 KiB example limit
and an in-memory ledger. They exercise the decision boundary for duplicate
delivery, quarantine, tenant isolation, exact recipients and staffed replies.
Independent signature verification, durable deduplication, actual quarantine
storage, MX propagation, mailbox access and a real round trip remain live
acceptance work for an authorized product adapter.
