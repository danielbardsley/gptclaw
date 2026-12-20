# Recover or replace the development host

Project data lives on a separate protected EBS volume. Compute, Codex
authentication, and the EC2-to-GitHub key are replaceable. All infrastructure
reconciliation must run through GitHub Actions and HCP Terraform.

## Break-glass access

Use the `ssm_start_session_command` Terraform output or the AWS console to open
a Systems Manager Session Manager shell. SSM is the first recovery path when
Tailscale, SSH, or Codex is unavailable.

Inspect without printing secrets:

```sh
cloud-init status --long
systemctl status gptclaw-bootstrap.service
journalctl -u gptclaw-bootstrap.service --no-pager
cat /var/lib/gptclaw/bootstrap-complete.json
findmnt /srv/forge
```

Do not print the Tailscale secret or dump the process environment.

## Planned instance replacement

The EC2 lifecycle prevents destruction and ignores AMI/cloud-init drift on an
existing host. New hosts still use the configured AMI and bootstrap. Routine
applies, including root-volume growth, preserve the current instance. Bootstrap
changes do not update the running host; use the reviewed in-place installers.
Intentional replacement requires a separate reviewed change to these lifecycle
guards, explicit replacement authorization, and the preflight below.

1. Quiesce writes beneath `/srv/forge/projects`.
2. Review `host_policy_revision` against the desired approved baseline before
   replacement; in-place updates do not automatically advance this pin.
   Confirm the Terraform plan retains `aws_ebs_volume.projects` and changes only
   the expected compute/attachment resources.
3. Use the [backup inspection runbook](./inspect-backups.md) to select a completed
   snapshot from the Terraform-managed DLM policy. Verify its source, encryption,
   and timestamp against the writes being protected. A scheduled snapshot may
   predate recent work; wait for an appropriate scheduled recovery point or
   design an explicitly reviewed pipeline backup before risking that work.
   Do not create snapshots with direct AWS CLI or console mutations.
4. Confirm the one-time [federation trust setup](manage-tailscale-federation.md)
   and non-secret client ID. Replacements enroll automatically; do not create
   or rotate an auth key.
5. Merge the reviewed change to `main`.
6. Manually dispatch the `apply` operation with confirmation
   `gptclaw-dev-host` and complete the environment approval when configured.
7. Verify SSM before Tailscale and SSH.
8. Verify the original filesystem UUID, `/srv/forge/projects`, ownership, Git
   status, Tailscale identity, and Codex executable.
9. Recreate the EC2-to-GitHub deploy key and reauthenticate Codex if the root
   volume was replaced.
10. Verify the automatically installed `host_policy_revision` using
    [Manage the reviewed host policy](./manage-host-agents.md). Recheck the actual
    remote profile and verify guidance in a fresh task before normal feature
    work. Older bootstrap versions require manual installation from a reviewed
    revision. Preserve authentication; do not restore the entire Codex home.

Removing `prevent_destroy` from the project volume requires a dedicated pull
request and explicit data-destruction review.

## Restore from snapshot

1. Select a completed snapshot using the backup inspection runbook. An actual
   restore drill is separate RES-002 work; metadata alone does not prove it.
2. Declare the recovered gp3 encrypted volume and controlled attachment in
   reviewed Terraform, using the snapshot ID and the intended instance's
   availability zone. Create both through GitHub Actions/HCP Terraform, leaving
   the live volume untouched. Do not give a test volume the active backup tag.
3. Mount it read-only through an administrator session and inspect the expected
   filesystem and repositories.
4. Return it to normal service only after validation.
5. Re-run the protected pipeline and retain GitHub/HCP run links.

Do not create a long-lived manual attachment or other infrastructure drift. Any
emergency change must be reconciled into Terraform immediately.

As of the SPEC-001 acceptance on 2026-09-06, the protected project volume had
no snapshot. Its content was limited to the reproducible repository clone.
SPEC-002 adds the backup policy in code. Confirm its deployed acceptance and
an appropriate completed snapshot before treating the host as protected storage.

## Host tool profile changes

For SYS-004 replacements, follow [Manage the host tool profile](manage-host-tools.md)
and compare the installed receipt's profile digest and deployment revision with
the reviewed source. Confirm the selected Ubuntu image includes the SSM
snap and all pinned downloads remain available. A historical profile with
expired channel approvals cannot be used for deployment or rollback.
Profile changes do not authorize a local installer or automatic package removal.

For SYS-001 replacements, also follow [Manage the rootless toolchain](manage-rootless-toolchain.md).
Preserve the declared forge UID/GID and subordinate range, verify the rootless
capability receipt, and reconstruct only explicitly selected user Quadlets. A
rollback must not restore dynamic identity allocation without verifying ownership
compatibility with the protected project disk.

## Common failures

| Failure | Response |
|---|---|
| HCP token rejected | Rotate only the failed plan or apply token. |
| AWS OIDC denied | Correct the exact organization/project/workspace/phase trust. |
| AWS permission denied | Add only the specific required action/resource and re-plan. |
| Wrong account or region | Correct inputs; never relax the provider allowlist. |
| Tailscale enrollment fails | Inspect federation issuer, audience, exact role/tag trust and client version through SSM; repair through the pipeline. |
| Project volume not found | Confirm attachment and Nitro by-id link; never format an ambiguous device. |
| Codex missing from login `PATH` | Re-run the official installer as `forge` and verify `sh -lc 'command -v codex'`. |
