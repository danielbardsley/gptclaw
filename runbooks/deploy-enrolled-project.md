# Deploy an enrolled production project

Use this guide for the [SPEC-055 demonstration](../docs/055-project-enrolment/spec.md).
The only AWS change allowed here is creating the empty service log group
`/ecs/<id>-production` with 30-day retention, then changing its `Revision`
tag. Leave the enrolment marker and `aws_cloudwatch_log_group.tasks[0]`
in the same state. This procedure cannot deploy an image, start a service,
open traffic, change Dev or alter account permissions.

**Live use is pending.** Only the project owner controls both branches. Every
push to `release/production` starts Deploy. Actions publishes a separate
minimal commit to `terraform/production`, the only branch HCP watches.
Neither branch requires rules. Anyone able to write to the generated
branch can bypass Actions and trigger HCP directly within the project's
AWS permissions. This includes a compromised publisher. Keep that branch
automation-only by convention, keep the legacy path disabled and revisit
this trust decision before adding writers, Apps or new AWS permissions.

## Prepare the private repository

Use reviewed GptClaw `main` for account administration. Keep the product's
approved full publisher pin for release verification. If those revisions
differ, verify that the caller, publisher, enrolment roots and generated
export still match the pin before pushing. Stop on a mismatch. Never point
the account helper at the application root. The registration helper produces
`export-<stage>-<generation>/` on the operator workstation. If missing,
run the [export helper](../templates/production/v1/enrol.py) from the
GptClaw root with the private registration directory outside Git.
Replace the sample arguments locally. Supply `--workspace-id ws-EXAMPLE`
only for the connected export while the workspace ID is absent from inventory.

```sh
python3 -B templates/production/v1/enrol.py export /absolute/private/directory OWNER/gptclaw
```

Transfer only these exported files to the private repository. Preserve
exact bytes, paths and ordinary non-executable file modes. Review the
candidate commit before pushing it to `release/production`. Never commit
the full inventory or setup data.

| Private path | Review |
|---|---|
| `.github/workflows/enrolment-deploy.yml` | The [caller](../templates/production/v1/workflows/enrolment-deploy.yml) must reference the [publisher](../.github/workflows/enrolment-publish.yml) at the approved full commit SHA. Reject a placeholder, tag or branch. |
| `environments/production/enrolment.json` | Check just this project's owner, repository, App identities, subject, account, region, workspace, stage and digest against the accepted inventory. |
| `enrolment/product/main.tf` | Use the [inert root](../templates/production/v1/enrolment/inert/main.tf) during proof and the [log group root](../templates/production/v1/enrolment/product/main.tf) only after activation. |
| `enrolment/product/.terraform.lock.hcl` | Include the [pinned lock](../templates/production/v1/enrolment/product/.terraform.lock.hcl) only in the active stage. Check it appears in the commit even when the product ignores lockfiles. |

Keep the source under `enrolment/product/` separate from any existing
`product/` service root. The publisher reads only the enrolment root and
writes it to `product/` on the generated branch. It never copies the
service root. Extra files, links or overrides in the enrolment root fail
review. The [publisher](../templates/production/v1/publisher.py)
reads private Git objects as data and checks out only its pinned GptClaw
revision. It generates the approved inputs and request metadata on
`terraform/production`. Never prepare that branch by hand.

## Prove the path before activation

1. After Terraform binds the publisher, push the provisional export
   once. No product AWS write grant exists yet. Verify the App installation
   is dedicated to this private repository, the generated branch contains
   only the inert root and its two generated JSON files, and no recursive
   workflow ran. Verify the owner, pinned workflow and source revision.
2. Connect and initialise through the administrative workflow. The
   [initialiser](../templates/production/v1/inert_run.py) must find one
   verified VCS configuration and empty state. Review the single marker
   creation there. Confirm through Actions and reconcile the HCP run
   against the provisional commit. Stop if a console run would be needed.
3. Push the connected export once. Verify one automatic HCP run for that
   exact generated commit, changing only the marker in place. Compare its
   run ID with the independently verified HCP result. Prove failure,
   dropped result, replay rejection and wrong-workflow rejection without
   production writes. Keep destructive cases in fixtures. Record evidence
   privately before granting access. The marker proves only the VCS path.

### Check whether HCP can report completion

Inspect GitHub checks and statuses for the **generated commit**. The
[receipt check](../templates/production/v1/publication.py) binds the HCP App
or bot ID, exact workspace run URL and one run ID. It requires one successful
terminal result labelled `applied`, or `planned_and_finished` for refresh.
Missing, replayed, conflicting or failed results stop publication. A passing
plan, owner email or metadata read alone cannot establish an apply.

[HCP VCS status checks](https://developer.hashicorp.com/terraform/cloud-docs/users-teams-organizations/organizations/vcs-status-checks)
can point to an organisation summary or a run stage. If native results lack
the required evidence, stop before activation. Keep organisation-wide
settings unchanged. A future proposal could use an independently reviewed
receiver for [authenticated HCP notifications](https://developer.hashicorp.com/terraform/cloud-docs/api-docs/notification-configurations#notification-authenticity).
It would need signature verification, expiry and replay protection, a trusted
binding to the exact workspace, run and commit, durable failure reporting and
a scoped read path for Actions. A notification without that binding remains
inconclusive. This profile installs no receiver or public callback and
admits no standing HCP token.

## Deploy by pushing the release branch

After activation, revoke all temporary registration credentials, including
provider inputs and dispatch secrets. Check the previous operation is
reconciled. From the private checkout, push the reviewed commit once.
Routine runs require no AWS sign-in, HCP token, copied run ID or second
confirmation. Verify the destination remote locally before using this
example. Wait for completion before pushing again.

```sh
git push origin HEAD:refs/heads/release/production
```

| Owner push | Reviewed `revision` value | Expected result |
|---|---|---|
| First active export | Empty string | One empty log group with four base tags and 30-day retention. |
| Next approved commit | Keep it empty | In-place `Revision` tag change to the source commit SHA. The ARN and creation time stay unchanged. |
| No-change proof | Set to `refresh` | Preserve the last effective revision. A fresh HCP plan completes with no changes. A skipped run fails verification. |

Restore the empty string on the next normal push. A reviewed explicit
40-character lowercase hexadecimal revision can instead pin an earlier
nonempty tag for recovery. Repeating an unchanged pinned tag fails.

Observe the single Actions run. The publisher uses a short AWS session to
retrieve only its signing key and revokes the one-repository installation
token after publication. The `publish` job waits for HCP. The separate
`readback` job verifies the metadata reader, name, account, region, ARN,
retention and exact tags. Compare the creation time with the prior result.
For acceptance, record both private role sessions for HCP plan and apply,
Actions ID, source and generated SHAs, request ID, HCP run ID and result,
readback, [cost](../docs/055-project-enrolment/costs.md) and unchanged Dev
marker. Keep identifiers in private evidence. Exclude credentials, logs,
plans and state. Verify both account roots separately through authorised
registration checks.

## Stop, recover or rotate

- **Failure before publication.** Confirm the tip and HCP history are
  unchanged. Correct the reviewed inputs or registration, then push a fresh
  commit. Never use **Re-run jobs**. Treat a skipped job as unverified.
- **Unknown write, late result or readback mismatch.** Freeze publication.
  Find the exact request and source in the tip's `product/release.json`.
  Compare the parent, manifest, HCP VCS revision, terminal status, role
  evidence and live metadata privately. Check owner notifications. Use
  registration observation for a lost administrative response. A failed or
  unresolved branch result requires separate reconciliation. Never replay
  an uncertain write, fabricate a receipt or force-unlock a workspace.
- **Rollback.** After verified success, restore an earlier approved
  nonempty tag via a new reviewed push to `release/production`. Removing a
  tag, changing permissions or repairing a partial apply requires a
  separately reviewed Terraform change through Actions and HCP. Preserve
  the group, workspace, ECR repository, branch and prior state.
- **Unexpected writers or suspected key compromise.** Stop pushes and
  have the authorised owner [suspend the publisher installation](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps).
  Treat signing-key disclosure as repository write compromise. Revoke
  exposed credentials at their issuers, account for outstanding sessions
  and independently inspect branch and HCP history. Suspension does not
  cancel an existing HCP run or prevent direct writes by other actors.
  Remove unauthorised access. Withdraw AWS grants only through the
  independent administrative Terraform path.
- **Rotation.** [GitHub App keys require explicit revocation](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps).
  The current inventory admits only the initial generation. Keep publication
  suspended until a reviewed administrative change supports rotation of
  the protected secret version. For scheduled rotation, transfer the new key
  through the ephemeral provider input, verify its identity and scope, then
  revoke the previous key and remove temporary copies. For compromise,
  revoke the exposed key immediately. Recheck both branches, writer access,
  credential removal and terminal reporting before resuming.
