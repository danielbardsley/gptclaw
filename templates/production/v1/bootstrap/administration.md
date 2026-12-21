# Bootstrap the GptClaw account foundation

For a new account foundation on HCP Terraform Free, follow the
[initial setup](../initial/README.md). The procedure below requires an
independent administrative path and support for scoped teams and policies.

The optional [bootstrap workflow](../../../../.github/workflows/foundation-bootstrap.yml)
prepares the foundation workspace and bindings. It cannot create its own administrative
trust, enroll a product or deploy one. Keep it disabled until the
[prerequisites](README.md#before-the-first-plan) are verified. Every change
uses committed Terraform through GitHub Actions and remote HCP execution.
Never apply locally or change AWS directly.

## Connect the existing administrator

Use a separately authorized HCP workspace with working directory
`bootstrap`, remote execution, auto-apply off and its existing policies.
Keep its provider permissions, roles and state separate from Dev, foundation
and product workspaces. Never copy their variables or credentials. Review
writers and installed apps first. Anyone able to modify workflows can
access repository secrets.

The existing administrative Terraform path binds three dedicated repository
secrets and enables the repository variable `BOOTSTRAP_ENABLED=true` only
when ready.

- `BOOTSTRAP_PLAN_HCP_TOKEN` and `BOOTSTRAP_APPLY_HCP_TOKEN` are distinct
  credentials scoped to the administrative workspace and phase.
- `BOOTSTRAP_TARGET` is private UTF-8 JSON of at most 32 KiB with exactly
  `workspace`, `workspace_id` and `management`. Use the administrative
  workspace name and ID. Names beginning with `gptclaw-dev`,
  `gptclaw-foundation` or `gptclaw-tailscale` are reserved. Include
  every [management field](management.tf), with the HCP organization in
  `management.organization`, the actual owner login in `github_owner`,
  `repository = "gptclaw"`, `repository_id = 1358399482`, `operator_id` and
  `github_owner_id` both `8332832`, `reviewers = []` and
  `public_foundation = true`.

Keep the issuer's sealed inputs exclusively in the administrative HCP
workspace. Never pass them as GitHub inputs or add them to the target.

## Run one phase at a time

| Phase | Protected HCP inputs | Expected change in the remote plan |
|---|---|---|
| `trust` | Omit both sealed inputs. | Exactly 22 additions. Check one admission resource, two AWS roles and two attachments, twelve HCP resources and five repository variables. |
| `tokens` | Supply [`sealed_phase_tokens`](README.md#establish-trust-and-bind-credentials) for both foundation phases. | Exactly two additions, `FOUNDATION_PLAN_HCP_TOKEN` and `FOUNDATION_APPLY_HCP_TOKEN`. |
| `records` | Retain both tokens and supply `sealed_foundation_records` for the [private foundation request](../sole-operator.md#manage-the-foundation-from-public-gptclaw). | Initially add only `FOUNDATION_RECORDS`. For each later request update only that binding. |

For each phase, choose a fresh opaque ID of 8–64 lowercase letters,
digits or hyphens starting with a letter or digit. From `templates/production/v1`,
run the [offline preparation command](../administration.py) on the same
private target supplied as `BOOTSTRAP_TARGET`. Substitute the path, phase
and ID in this example.

```sh
python3 -B administration.py prepare /private/target.json trust 7d2145acec764801
```

Keep the target outside Git. Commit only the emitted `request_id`, `phase`
and `target_sha256` JSON object as
`templates/production/v1/environments/bootstrap/request.json`. The
[foundation request](../sole-operator.md#manage-the-foundation-from-public-gptclaw)
has its own ID and file. Reconcile any outstanding run before replacing
either request.

1. The project owner manually dispatches `foundation-bootstrap.yml` on
   current `main` with `operation=plan`, the committed `request_id` and
   empty `run_id`. Record the GitHub and HCP run IDs.
2. Inspect that exact run inside HCP. Verify the workspace, commit,
   inventory, permissions, policy results and every proposed value against
   the authorized scope. The apply checks reject deletes, imports and
   unexpected counts. A matching count alone cannot prove scope. Review
   plans inside HCP without downloading them.
3. For an authorized change, dispatch `operation=apply` on the same current
   commit with the same request and the exact HCP `run_id` within one hour
   of run creation. Verify the resulting inventory before moving to the
   next phase.
4. On interruption use `operation=observe` with that request and the run ID
   if known. Stop on ambiguity or unexpected changes. Follow
   [recovery](README.md#rotation-and-recovery) before replanning. Keep
   private inputs and provider details out of public logs and reports.
