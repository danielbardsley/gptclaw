# Initial account setup on HCP Terraform Free

Use the [bootstrap workflow](../../../../.github/workflows/foundation-bootstrap.yml)
only for the first two create-only runs. Both start from empty state.
The project owner reviews each plan in HCP and confirms that exact run from
GitHub Actions. No infrastructure changes are made on the operator's machine.

| Request phase | HCP workspace and working directory | Managed additions |
|---|---|---|
| `initial-trust` | `gptclaw-bootstrap` · `bootstrap` | 14 in [trust](trust.tf) and [workspace](workspace.tf) |
| `initial-account` | `gptclaw-foundation-<account-id>` · `foundation` | 2 in [the empty registry](foundation/account.tf) |

The first phase creates the second workspace. The second phase uses its
own AWS identities for a monthly account budget. The initial roots have no
team, policy-set, GitHub provider or application resources. The AWS issuer,
Dev, DNS, application repositories and other HCP workspaces stay unchanged.
The budget sends an alert at 80% actual spend. It does not cap spending.
Confirm the budget and recipient before requesting the second phase.

## Prepare the administrative access

1. In the existing HCP organization, check the
   [Free resource limit](https://developer.hashicorp.com/terraform/cloud-docs/overview#technical-limits)
   across all projects. Reserve room for both plans. Check for conflicting
   project, workspace, IAM and budget names. Verify the existing
   `app.terraform.io` OIDC provider's Terraform ownership and
   `aws.workload.identity` audience using the approved non-root administrator
   on the operator's machine. Do not change or replace this issuer.
2. Use an empty CLI-driven workspace named `gptclaw-bootstrap` with
   [remote execution](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/settings),
   Terraform 1.16.5 and working directory `bootstrap`. Disable auto-apply,
   [destroy plans](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/settings/deletion),
   VCS connections, triggers and all state sharing. Inspect inherited
   variable sets, access and credentials on both workspaces before each run.
   Use an isolated project if the current one supplies Dev credentials.
3. Review GptClaw's writers, installed apps and current main workflows.
   Create the empty GitHub environment `foundation-initial` with
   [selected deployment branches](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)
   and a single **branch** rule `main`. No tags, wildcards or repository
   copies of the environment secrets. Keep `BOOTSTRAP_ENABLED`,
   `PUBLIC_FOUNDATION` and `INITIAL_FOUNDATION` unset until ready.
4. Check the existing Dev and federation access with the project owner.
   [Owner tokens](https://developer.hashicorp.com/terraform/cloud-docs/users-teams-organizations/api-tokens)
   can administer every workspace in the organization. Separate state
   and AWS roles cannot protect against misuse of those tokens. Confirm
   who controls all active owner tokens, including older automation.
   Resolve any untrusted access before adding credentials. Preserve Dev.

## Bound the temporary exception

The project owner authorized a short-lived HCP owner token in the main-only
environment for initial foundation setup only. Every workflow on that branch
could request the environment. Never use a standing Dev credential, an
unrestricted repository secret or a product repository. Keep all credentials
out of the development host, chat, logs, request records and Git. Do not
overwrite an existing token or rotate unrelated credentials.

Before activation, agree the exact window, verify the temporary non-root
AWS session and authorize the HCP provider input. Record the owner,
purpose, expiry in UTC, affected systems and removal checklist privately.
The first run needs all of the following.

- One newly issued, expiring [owners team token](https://developer.hashicorp.com/terraform/cloud-docs/api-docs/team-tokens)
  in the GitHub **environment** secret `INITIAL_HCP_TOKEN`. Verify its
  expiry independently. The request deadline limits workflow use and
  cannot revoke an HCP credential.
- The [TFE provider](https://registry.terraform.io/providers/hashicorp/tfe/0.84.0/docs)
  also needs organization administration to create the new project and
  workspace. Confirm use of the same short-lived token as sensitive
  environment variable `TFE_TOKEN` in **gptclaw-bootstrap only** before
  adding it. HCP's normal run credential lacks this authority.
- One approved, scoped temporary AWS session in the same HCP workspace
  as the **sensitive environment variable** `TF_VAR_bootstrap_session`.
  The provider consumes the session through an ephemeral Terraform input.
  Use the [temporary session procedure](#scope-the-temporary-aws-session)
  after preparing the request. Never supply root, long-lived keys or
  a session from Dev, product or foundation automation. Keep AWS
  credentials out of GitHub.

Use the shortest usable lifetime. Revoke on completion, interruption or
expiry of the approved window, whichever comes first. If any input cannot
be protected or expires during setup, stop and reconcile before retrying.

## Prepare one request

On the operator's trusted machine, in the reviewed
`templates/production/v1` directory, prepare a private JSON file outside
Git. Use exactly these fields. No credentials belong in the file.

| Field | Source |
|---|---|
| `organization`, `workspace_id` | Exact HCP organization and workspace ID for this phase |
| `account_id`, `region` | Approved 12-digit AWS account as a string and region |
| `expires_at` | UTC in `YYYY-MM-DDTHH:MM:SSZ` form, at most two hours ahead and within the credential window |
| `administrator_arn` | Trust only. Exact IAM user or STS assumed-role ARN reported by `aws sts get-caller-identity` for the approved session |
| `budget_usd`, `alert_email` | Account only. Approved positive whole-dollar monthly amount and single alert recipient |

Run the offline helper using the selected phase and a new opaque request
ID of 8–64 lowercase letters, digits or hyphens, starting with a letter
or digit. For example, for the first phase run

```sh
python3 -B administration.py prepare /private/initial.json initial-trust 5d91b73fb62c4cfe
```

Commit only the emitted three-field pointer as
`templates/production/v1/environments/bootstrap/request.json` through a PR.
Check that no private data appears in Git or the PR. Supply the exact private
JSON as the GitHub environment secret `INITIAL_TARGET`. The public request
contains a fingerprint, request ID and phase. Run IDs and status are public.

## Scope the temporary AWS session

Use a trusted operator workstation with a recent AWS CLI v2. For an IAM
administrator use [browser sign-in](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sign-in.html)
with MFA and a fresh dedicated CLI profile. Verify the AWS account and
caller ARN privately. Use the same principal in the trust request.
Confirm the CLI supports `aws sts get-scoped-credentials` with
`--generate-cli-skeleton input`, which makes no request. Never create a
long-lived key to get past a missing command or permission.

After the request has merged, run the offline helper against that private
target. Inspect the session policy locally. It grants only the issuer
lookup, creation and reads for the named IAM resources, and the two
phase-specific attachments. It cannot update the issuer, delete IAM
resources or pass a role.

```sh
python3 -B administration.py session-policy /private/initial.json > /private/scope.json
```

Use [GetScopedCredentials](https://docs.aws.amazon.com/cli/latest/reference/sts/get-scoped-credentials.html)
with that policy on the regional STS endpoint. It can only reduce
permissions and lifetime. Request no more than the remaining session time.
Use a trusted clipboard with history and syncing disabled, clear it promptly
and do not display or save the credential response. For example, on macOS
with the approved region and a profile named `gptclaw-initial`, the following
command copies only the short-lived session object to the clipboard.

```sh
aws sts get-scoped-credentials --profile gptclaw-initial --region us-east-1 \
  --policy file:///private/scope.json --query Credentials --output json \
  --no-cli-pager | pbcopy
```

Paste that object directly into the sensitive HCP environment variable
`TF_VAR_bootstrap_session` in `gptclaw-bootstrap`. Clear the clipboard.
If the session is too short to review and confirm a plan, stop. Never
substitute an unrestricted credential or refresh an in-flight plan.
The provider checks the exact identity. Its ARN alone cannot prove that
the scope reduction was applied. Verify the approved session issuance
and expiry independently.

## Execute and reconcile

1. Once ready, set repository variable `INITIAL_FOUNDATION=true`. The owner
   dispatches **Account foundation bootstrap** on current main with
   `operation=plan`, the committed request ID and no run ID. Record the
   GitHub and HCP run IDs. No other deployment profile may be enabled.
2. Inspect every address and value privately in HCP. Reject drift,
   replacements, changes, imports, removals and any unexpected access.
   GitHub checks the archive, identity, deadline and aggregate counts.
   Only the operator's review checks the proposed values. No mandatory
   HCP policy set is assumed on Free.
   - Trust requires one admission record, a boundary, two managed phase
     policies, two IAM roles, two attachments, an HCP project, workspace,
     workspace settings and three AWS dynamic credential variables.
     Verify each role's exact HCP subject and phase. Verify only the
     selected budget ARN is allowed. AWS groups budget deletion and creation
     under [ModifyBudget](https://docs.aws.amazon.com/service-authorization/latest/reference/list_awsbudgetservice.html).
   - Account requires only `terraform_data.admission` and
     `aws_budgets_budget.limit["account"]`. Confirm the approved recipient,
     monthly amount and plan identity. Reject inherited provider credentials.
3. Dispatch `operation=apply` on the same main commit and request with the
   reviewed HCP run ID within one hour of run creation and before expiry.
   Never confirm in HCP or apply locally. If the receipt is lost, use
   `observe` with the original request and known run ID. Reconcile privately
   in HCP if credentials expire. Never resubmit an ambiguous operation.
4. Verify the resulting inventory and AWS role sessions independently.
   After trust, immediately remove `TF_VAR_bootstrap_session` and
   `TFE_TOKEN` from bootstrap. End the temporary AWS session per the
   approved access procedure. The new workspace uses only the three
   Terraform-managed OIDC settings. Prepare a new pointer for
   `initial-account` with the new workspace ID and repeat these steps
   inside the authorized window. Do not extend access to wait for review.

## Close access

Disable `INITIAL_FOUNDATION`, revoke the temporary credential **in HCP**,
remove both GitHub environment secrets and verify bootstrap has no temporary
provider variables. Confirm revocation and record sanitized run IDs,
inventory, expiry and cleanup times. Preserve both states. On partial
failure, retain the inventory for a separate corrective Terraform plan.
Do not unlock another run, destroy the workspace or reuse this path for
recovery, product enrollment or ongoing operations.

The [full registry](../foundation/README.md) uses the same account budget
and admission addresses. Adding projects requires separate reviewed
delegation, a durable Free-compatible dispatch and policy design, and a
repeat no-change plan. The two initial runs grant no product access.
