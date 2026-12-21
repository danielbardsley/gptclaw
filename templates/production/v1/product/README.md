# One product environment

Copy this root with the versioned launch kit into the adopting repository.
Its HCP working directory is `product`. Use a separate workspace and registration
for each staging and production environment. The protected GitHub workflow
packages this root, the provider lock, approved public bytes and the reviewed
configuration. Every asset change, including a traffic switch or restore,
requires a remote reviewed Terraform run through that workflow. Keep the
private EC2 host, development data, fake mail and host workspace out of this path.

## Bind the inputs

Put only non-secret values in the environment's reviewed `config.json`.
[The input definitions](variables.tf) and the [mock plans](tests/product.tftest.hcl)
show the exact schema. The examples use synthetic data and dates.

| Key | Contract |
|---|---|
| `registration` | Copy the exact foundation output for this workspace. It contains `project`, `environment`, `region`, `account_id`, `zone_name`, `zone_id`, `cidr`, `registry_url`, `boundary_arn`, `origin_access_control_id`, `alert_topic_arn` and `edge_alert_topic_arn`. Verify its hash at dispatch. No access to foundation state is needed. |
| `release` | Specify `ingress` as `regional`, `edge` or `static`. Set `host` to a single label inside the enrolled zone, `traffic` to `closed`, `restricted` or `public`, and `mail` to `off`, `restricted` or `live`. Supply a single approved external IPv4 address in `probe_ip` for restricted traffic and operator probes. |
| Dynamic service | Supply `release.slots` as a map of `blue` and/or `green` to approved `sha256:` image digests and `release.active` as one deployed key. The task runs a single HTTP container on 8080. Set `database` and `email_enabled` inside `release` for the pilot. A stateless API can omit both when its image requires neither. |
| Capacity | `release.count` and `max_count` set per-slot minimum and maximum tasks, initially 2 and 4. Reserve capacity for overlap and ECS rolling replacements. The WAF `rate_limit` defaults to 600 requests per IP per five minutes. Review [alarm thresholds](operations.tf) against the product's limits and test both regional and edge notification delivery. |
| Static site | Register `static=true` in the foundation to provision a project-specific origin access control. Check that it always signs with SigV4. Dynamic registrations carry an empty ID. Omit slots and data services. Declare `release.static_files` as a map from relative paths under `product/public` to objects with lowercase hex `sha256` and `content_type`. Include `index.html`. Replace the sample and its test manifest together. Only reviewed files enter the bundle. Retain prior exact files for rollback. |
| `database` | Required only when `release.database` is true. Select an available PostgreSQL 16 or 17 minor `version`, `instance_class`, `multi_az`, `storage_gib` and `backup_days`. Database `pilot` is private, encrypted and deletion protected. Review the UTC 02–03 backup and Sunday 04–05 maintenance windows. Schedule explicit minor upgrades. |
| `migration` | Omit during normal service. For a one-time task provide `slot`, exact bundled migration SQL `digest` (64 lowercase hex digits), `prior_schema` and a UTC `at` in `YYYY-MM-DDTHH:MM:SS` format. Retained data also needs `backup_id` beginning with the database identifier and a hyphen, or its snapshot ARN, and `backup_verified_at` in epoch seconds. Use only a restore-tested backup for this generation. |
| HCP-only `secrets` | The database profile needs a protected, sensitive ephemeral input object with distinct high-entropy `runtime` and `migrator` passwords of 32+ characters and a string `users` containing the pilot's JSON allowlist. The foundation binds its ephemeral `database_inputs` entry as a sensitive, write-only workspace environment variable. Set the enrolled `secret_generation` equal to the release generation before planning. Never add these to files, workflow arguments, a plan report or test evidence. |

The `users` JSON maps two to ten controlled user IDs to objects with a distinct
approved `email` and `token_sha256`. Use the pilot's exact login contract.
No customer directory or general authorization model is supplied. Replace that
binding and review its privacy and access controls before customer onboarding.
Only write-only Secrets Manager versions receive input values. The service
execution role can fetch the runtime and user entries. A separate migration
execution role can fetch the RDS-managed administrator secret and database role
credentials. The application task role never gains that access.

## Verify the account boundary in rehearsal

Use reviewed, isolated credentials only through the protected workflows. Verify
the following with sanitized metadata and denial outcomes before opening routes.
A missing key grant, unsupported regional feature or failed policy condition stops
that operation. Resolve the ownership or service design in the foundation.

- **Encryption.** Confirm storage and snapshot encryption for the primary and
  any restore, TLS with host and CA verification from each database client,
  Secrets Manager encryption and private task access. The profile uses AWS
  managed keys for RDS and Secrets Manager, SSE-S3 on static objects and
  SQS-managed encryption on the feedback queue. No customer-managed key or SNS
  topic encryption is configured. Review the feedback payload, retention and
  key policy with the project owner. If encrypted SNS or customer-managed keys
  are required, hold delivery until Terraform supplies the keys, policies and
  exact service grants and a delivery test succeeds.
- **Secret access.** Confirm the [RDS managed password requirements](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html)
  for the chosen region and verify that creation is constrained to the tagged
  project DB via RDS. Confirm the administrator secret ARN matches the selected
  instance. Only the migration execution role may retrieve that password. Check
  that plan and apply can read application version metadata through
  `ListSecretVersionIds` and cannot fetch secret values. The
  [pinned provider's write-only path](https://github.com/hashicorp/terraform-provider-aws/blob/v6.68.0/internal/service/secretsmanager/secret_version.go)
  uses version metadata. During rotation verify that the previous and current
  labels are distinct before execution. Require cross-project read and write
  denials. Exclude values, credentials and raw plans from evidence.
- **Ingress.** Confirm the regional [ALB association permissions](https://docs.aws.amazon.com/waf/latest/developerguide/security_iam_service-with-iam.html)
  for the selected Web ACL and load balancer. For CloudFront confirm the
  us-east-1 ACL and certificate, and test direct-origin denial. After policy
  propagation verify rejection of the default distribution hostname, unapproved
  Host headers, out-of-scope IPs and forged probe headers. Exercise the rate
  limit with a bounded, authorized test. Confirm the regional and edge alarms
  reach the responsible operator.
- **Mail.** Require [identity-scoped SESv2 access](https://docs.aws.amazon.com/service-authorization/latest/reference/list_sesv2.html)
  for `notify.<zone>`. Leave sending off while DNS propagates. Check the three
  Easy DKIM CNAME targets against the [regional SES endpoint](https://docs.aws.amazon.com/general/latest/gr/ses.html), sender
  verification, DKIM, custom MAIL FROM, DMARC alignment, regional limits and
  suppression. Confirm the sender policy remains absent on a failed verification.
  Verify a genuine bounce or complaint travels only from this configuration set
  through its SNS topic to its encrypted SQS queue. Test a rejected sender,
  unapproved recipient, replayed event and the off switch without real user data.

## Prepare, verify and switch

1. Confirm the foundation's quota, protected HCP identities, permissions boundary,
   zone, alert subscriptions, immutable build registry and scoped service grants.
   Resolve missing grants by foundation review. Check the target region supports
   the selected features and service-linked roles. Review two NAT gateways per
   networked environment, private task HTTPS egress, database size and WAF costs.
2. Start closed with sending off. For an empty database, schedule
   `prior_schema=0` with no backup fields. Allow enough time for the reviewed
   apply, RDS creation, certificate validation and permission propagation. Record
   the intended UTC execution and a completion deadline. A missed time, missing
   task, nonzero exit or incomplete ledger blocks progression. Inspect the
   exact schedule, ECS task digest, exit status and database generation through
   scoped observations. Reconcile any ambiguity before rescheduling. Automatic
   scheduler retries are disabled. The schedule remains managed until removed.
3. Remove the migration in a reviewed follow-up after verifying the schema.
   This permits service startup. For a compatible v1 to v2 upgrade schedule
   `prior_schema=1` on the inactive slot. The existing slot continues to serve
   while migration runs. Remove the schedule after verification to start the
   candidate. For a code-only upgrade keep both digests and omit migration.
4. Enable restricted access only within approved scope. Probe `/ready` and
   `/health` from the approved IP using `X-Release-Slot` set to the slot name.
   Check a denied request independently. The ALB publishes only the pilot's
   web, asset, session and request paths. Adapt the route table and test it
   against the real application before adopting a different API. Regional
   requests go directly to the HTTPS ALB. The edge variant uses a private
   [CloudFront VPC origin](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/private-content-vpc-origins.html),
   [AllViewer](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-managed-origin-request-policies.html)
   and [CachingDisabled](https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/using-managed-cache-policies.html).
   Verify Host, authorization, cookies, cross-user isolation, public errors and
   blocked origin access. Static content uses a private versioned S3 origin.
5. Confirm the sender `no-reply@notify.<zone>`, envelope DNS, DKIM, DMARC,
   SES region access and quotas. The active slot alone receives sending and
   [feedback](https://docs.aws.amazon.com/ses/latest/dg/event-publishing-add-event-destination-sns.html)
   queue permissions. Test a controlled receipt and suppression. The allowlist
   is enforced in the application. This profile supports outbound receipts only.
   A monitored mailbox or receiving handler requires a separate reviewed
   provider, Terraform assets and acceptance before enabling that flow.
6. Review a separate switch of `active` after readiness. Quiesce mail before
   moving the sender role and verify no outstanding work. Re-enable only after
   the switch. Treat individual ALB rule updates and DNS propagation as
   non-atomic. Check both revisions work during overlap. Verify the external
   journey, alarms and actual serving digests before draining the old slot.
   Keep the previous release for recovery until the observation window passes.
7. To contain a failure, use the authorized closed/off change and verify cached
   DNS clients are denied. For a compatible recovery switch back to the prior
   verified slot. Otherwise isolate, preserve all writes and plan a forward fix
   or restore. For a static rollback republish the approved prior manifest and
   matching bytes through Terraform. Retain version history under data policy.

## Recovery, rotation and evidence

For point-in-time recovery, add a key such as `restore-a` to
`database.restores` with an exact UTC RFC 3339 recovery time. Keep
`database.selected` on `primary`. The source and restore remain protected.
Check backup freshness, restored rows, roles, reads and writes on an isolated
verification path. Reconcile later writes, credentials and any loss before a
separate approved connection switch. The profile restores from the primary.
Further recovery from a restored target requires a reviewed source change.

For password rotation, first withdraw traffic and mail. Verify the current
backup, then change the protected inputs, increment `release.secret_generation`
and schedule `migration.rotate=true` with `prior_schema=2`. This pauses services
and binds both current and previous versions to the one-time rotation task.
Require completion, fresh access and stale-login denial. Stop on partial
rotation and preserve both versions. After reconciliation remove the job and
verify refreshed tasks under restricted access before reopening. Never reuse
an old credential set to resolve an uncertain result.

The `deployment` output describes the normalized declaration. Its configuration
hash includes Terraform defaults. The workflow separately checks the exact
reviewed JSON hash. The `inventory` output provides non-secret resource anchors.
Compare all resource instances with the plan, protected run IDs and provider
observations. Keep state and plans in HCP. Record backup freshness, response
latency, failures, real inbox delivery and owner decisions separately.

Run these offline checks from this directory after provider setup.

```sh
terraform fmt -check -recursive
terraform init -backend=false -input=false -lockfile=readonly
terraform validate
terraform test
```

Mock plans exercise declarations and rejections. Live provider permissions,
RDS bootstrap and restore, certificate renewal, rotation, delivery and public
journeys still require an authorized isolated rehearsal. No local apply,
direct production upload, credential lookup or destructive recovery command
belongs in this workflow.
