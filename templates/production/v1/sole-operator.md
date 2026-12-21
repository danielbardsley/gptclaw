# Manage the foundation and private products as the sole operator

Use [GptClaw's foundation workflow](#manage-the-foundation-from-public-gptclaw)
in the existing public repository. Keep each product and its build and
release workflows in its own private personal repository. No new management
repository, GitHub Pro or Enterprise features are needed. Adoption of the
workflow authorizes no live run. The [reviewed profile](README.md#where-to-start)
remains available for teams and static sites.

**Every repository writer is trusted with that repository's deployment
credentials.** A writer or installed app that can change workflow code
could read repository secrets, change identity checks or submit a different
configuration. Separate plan and apply credentials limit the jobs as written.
They cannot enforce a second person's approval. Review writers, installed
apps, Actions permissions and pinned dependencies before binding credentials.
See [GitHub's secure use guidance](https://docs.github.com/en/actions/reference/security/secure-use).
If trust changes, suspend dispatch, revoke and rotate affected credentials,
reconcile runs and review the enrollment before continuing.

## Prepare the repositories

The GptClaw workflow manages only the account foundation. Product and
administrative credentials stay separate. Keep development identities,
permissions, workspaces and data separate. Confirm the repository and
owner IDs, exact names, default branch `main`, active status and absence
of a fork. Keep the existing administrative trust path independent of
the foundation, product repositories and the development host. Only committed
Terraform initiated by GitHub Actions and executed remotely in HCP
Terraform may provision or change production assets, including bootstrap,
enrollment, secrets, recovery and retirement.

The public foundation runs in place. For a private product or an existing
private management repository, copy the following tracked files from one
reviewed version, preserving paths, modes and lockfiles. The same owner
may perform all dispatches.

| Private repository | Install at its root |
|---|---|
| Both | [launch.py](launch.py), [release.py](release.py), [sole_operator.py](sole_operator.py) and [operator-launch.yml](workflows/operator-launch.yml) as `.github/workflows/launch.yml` |
| Management | [foundation/](foundation/README.md) and its records in `environments/foundation/` |
| Product | [product/](product/README.md), the application under `pilot/`, [probe.py](probe.py) and [operator-build.yml](workflows/operator-build.yml) as `.github/workflows/build.yml` |

Adapt the application tests, build context and source-tree checks together
if the product uses another directory. No GitHub environments, new branch
rules, required checks, independent reviews, artifact signing or attestations
are needed. Preserve any existing protections. Changing an existing reviewed
enrollment requires its own migration plan covering existing protections,
credentials and pending runs.

## Manage the foundation from public GptClaw

Use only [`.github/workflows/foundation.yml`](../../../.github/workflows/foundation.yml)
on GptClaw's current `main`. Its working directory is `templates/production/v1`.
The workflow sets `RELEASE_PROFILE=gptclaw-foundation` and fixes the target
to `foundation`. Leave the development host workflow untouched. Anyone
can read the public workflow and run logs. Keep private project names,
registry contents, account details and records out of Git, PRs, logs and
artifacts. Use opaque request IDs. GitHub and HCP run IDs and run status
are public.

1. In the independent [administrative bootstrap](bootstrap/README.md),
   set `management.public_foundation = true`, `repository = "gptclaw"`,
   `repository_id = 1358399482`, `operator_id = 8332832` and
   `github_owner_id = 8332832` in the management object. Verify the
   repository owner and omit `reviewers`. Use the phase bindings
   [below](#enroll-the-owner-through-terraform). Bootstrap enables
   `PUBLIC_FOUNDATION=true` in this repository only. Terraform pins
   `FOUNDATION_TARGET_SHA` to the SHA-256 of the account ID, region, HCP
   organization, workspace name and workspace ID in that order, separated
   by line feeds with no trailing newline. Keep the five values private.
2. Keep the [foundation records](foundation/README.md#review-an-enrollment)
   in an authorized private location outside Git. Assemble one compact
   UTF-8 JSON object with exactly three fields. Set `release` and `config`
   to the complete objects from `release.json` and `config.json`. Set
   `workspace_id` to the foundation workspace ID, of the form `"ws-..."`.
   Include no credentials or secret values. The cleartext limit is 32 KiB
   including whitespace. Use this combined object for fingerprinting and
   sealing. From the kit directory run
   `python3 -B launch.py fingerprint /private/path/outside_git.json`.
3. Reconcile outstanding runs before replacing either record. Commit only
   the public pointer at `templates/production/v1/environments/foundation/request.json`.
   Use the same opaque `request_id` as the private release object. Choose
   8–64 lowercase letters, digits or hyphens starting with a letter or digit.
   Set `sha256` to the 64 lowercase hexadecimal characters from the combined
   fingerprint. The public record has exactly this shape.

   ```json
   {"request_id":"<opaque-id>","sha256":"<64 lowercase hex>"}
   ```

4. For every new request, have the approved issuer seal the compact JSON
   under the current GptClaw Actions repository public key. Pass `key_id`
   and `ciphertext` through the protected administrative HCP input
   `sealed_foundation_records`. Use a separate administrative Terraform
   run from GitHub Actions to bind the repository secret
   `FOUNDATION_RECORDS`. Preserve both phase credentials and confirm
   the registration has no unrelated changes. Keep the exact sealed
   binding through planning, application and observation.
5. The owner dispatches `foundation.yml` with `operation=plan`, the same
   `request_id` and an empty `run_id`. There is no target input. Review
   the exact remote plan in HCP, including mandatory policy, inventory,
   cost, access and impact on neighbors. For an authorized change use
   `operation=apply` on the same current main commit with the same request
   and the exact HCP `run_id`. Use `operation=observe` to reconcile a lost
   receipt with the same public pointer and private record. On a mismatch
   or change, reconcile the existing run before issuing a new request. Keep
   provider observations and plan details private.

## Enroll the owner through Terraform

1. Use the [administrative bootstrap](bootstrap/README.md) with
   `management.operator_id` and `management.github_owner_id` set to the
   same positive numeric owner ID. Set `management.repository_id` to the
   **management** repository ID. Omit `reviewers`. Verify the existing HCP
   issuer, phase roles, policy and isolated state. Missing administrative
   trust or a missing credential issuer blocks bootstrap.
2. In the [foundation registry](foundation/README.md#review-an-enrollment),
   set `registry.projects.<id>.operator_id` equal to that project's
   `github_identity.owner_id`. Pin `github_identity.repository_id` to the
   **product** repository ID. Omit `reviewers` and
   `github_identity.required_checks`. Each entry selects its own profile.
   Review the distinct workspaces, zone, CIDRs, cost and capacity and
   confirm the plan leaves neighboring projects unchanged.
3. Verify the issued [GitHub OIDC subject](https://docs.github.com/en/actions/reference/security/oidc)
   matches `repo:OWNER@OWNER-ID/REPOSITORY@REPOSITORY-ID:ref:refs/heads/main`.
   The build role may push to its own Terraform-managed build registry.
   HCP assumes separate AWS roles for infrastructure plans and applies.
   On an identity mismatch, stop and reconcile the enrollment.

At each level, first plan and apply without **new** token bindings.
Preserve all other bindings. Verify the workspace and teams, then have the
authorized issuer seal a distinct expiring team credential for each phase
under the destination repository's current Actions public key. Supply
`key_id` and `ciphertext` only through the protected `sealed_phase_tokens`
input in HCP. Use `plan` and `apply` keys for bootstrap and
`<project>-<environment>-<phase>` for enrollment. Review and apply that
binding change separately. Never put sealed values, credentials or plans in
Git, workflow inputs or reports.

| Repository | Terraform-managed Actions variables | Terraform-managed Actions secrets |
|---|---|---|
| All | `PROJECT_OWNER_ID`, `RELEASE_OPERATOR_ID`, `RELEASE_REPOSITORY_ID` | Use only the credentials for this repository below. |
| Public GptClaw | `PUBLIC_FOUNDATION`, `FOUNDATION_TARGET_SHA` | `FOUNDATION_PLAN_HCP_TOKEN`, `FOUNDATION_APPLY_HCP_TOKEN`, `FOUNDATION_RECORDS` |
| Private management | `FOUNDATION_ACCOUNT`, `FOUNDATION_REGION`, `FOUNDATION_HCP_ORG`, `FOUNDATION_HCP_WORKSPACE`, `FOUNDATION_HCP_WORKSPACE_ID` | `FOUNDATION_PLAN_HCP_TOKEN`, `FOUNDATION_APPLY_HCP_TOKEN` |
| Product | `AWS_REGION`, `REGISTRY`, `BUILD_ROLE`. For each enrolled target prefix `HCP_ORG`, `HCP_WORKSPACE`, `HCP_WORKSPACE_ID` and `REGISTRATION_SHA` with `STAGING_` or `PRODUCTION_`. | `STAGING_PLAN_HCP_TOKEN`, `STAGING_APPLY_HCP_TOKEN`, `PRODUCTION_PLAN_HCP_TOKEN`, `PRODUCTION_APPLY_HCP_TOKEN` for enrolled targets only |

## Prepare a container release

1. The project owner manually dispatches `build.yml` on current `main`.
   Check tests and scan results, source SHA, project registry and immutable
   digest. Copy `candidate.json` unchanged from the successful build's
   `candidate-<commit-sha>` artifact to `environments/<target>/` within the
   14-day retention window. Use the original successful run, never a rerun.
   Check that GitHub run and job metadata remain available for promotion
   and any planned rollback. Missing metadata blocks verification.
2. Follow the [product record steps](README.md#prepare-a-product-change).
   In `release.json` omit `gates` and `evidence.attestation`. Set
   `evidence.build` to the original GitHub workflow run ID as a decimal
   string such as `"123456789"`. Keep test and scan references. Production
   and cutover require `evidence.rehearsal` equal to the digest actually
   exercised in staging. Retain that evidence after retiring temporary
   staging. Use the same candidate and separate configuration for production.
3. Run `python3 -B launch.py check --single-operator environments/staging/release.json`
   or substitute `production`. This validates the record offline. The launch
   workflow also checks the original build run, application tree and digest.
   GitHub run metadata supplies the evidence. There is no signature.
   The [foundation record](foundation/README.md#review-an-enrollment)
   uses its own inventory schema and needs no container build.

## Dispatch and reconcile

For [public GptClaw](#manage-the-foundation-from-public-gptclaw), use
`foundation.yml` with its fixed target. For private repositories the
owner manually runs `launch.yml` on current `main` with the selected
`target`, `request_id` and operation `plan`, leaving `run_id` empty.
Record the GitHub and HCP run IDs. Review the exact remote plan, mandatory
policy outcome, current inventory, cost, access, data, backups, rollback
and intended effects. For retained data verify the restore-tested backup.
A plan alone authorizes no public traffic, mail or migration.

For an authorized change, dispatch `apply` with the same commit, target and
request plus that exact **HCP** `run_id`. If the plan expires or the commit
changes, reconcile the old run before requesting a fresh plan. For a lost
receipt use `observe` on the same request, supplying the run ID if known.
Follow the [observation and recovery steps](README.md#dispatch-and-observe).
Verify actual inventory, health, isolation and a repeat no-change plan.
Keep development running privately with separate credentials and data.
