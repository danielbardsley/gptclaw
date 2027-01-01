# Register a production project on HCP Terraform Free

Use this procedure once per private repository after the project owner
authorises the [SPEC-055](../docs/055-project-enrolment/spec.md) changes
and [costs](../docs/055-project-enrolment/costs.md). It continues the
two existing account states. A project gets one new production workspace.
There is no staging deployment. Routine use is [one release push](deploy-enrolled-project.md).

**Before live use**, the project owner must have exclusive control of the
private repository. No rules are installed or checked on either branch.
A direct push to `terraform/production` can trigger HCP outside Actions.
Use `release/production` for all owner pushes. Review installed Apps,
writers and existing workflows. Stop on unexpected access, an existing
output branch, a conflicting `enrolment/product/` directory or another enabled
production deployment path.

## Prepare once on the owner's workstation

Use Python 3.12, GitHub CLI signed in as the owner on github.com and a
clean checkout of the reviewed GptClaw `main`. Run commands below from
the repository root. Substitute an absolute private folder and the public
repository name. Keep the folder outside any checkout and cloud sync,
with an owner-only ACL on Windows or mode 0700 on Unix. Use encrypted
storage and keep a private backup of the last accepted inventory. Never
use the Dev host, commit private records, send tokens in chat, or copy
credentials into command arguments.

1. Reconcile the [initial applies](../docs/054-production-launch/acceptance.md#initial-account-on-hcp-terraform-free).
   Verify Dev health and record a non-sensitive marker. Confirm the original
   setup tokens are revoked, both temporary bootstrap variables removed
   and `foundation-initial` empty. Keep `INITIAL_FOUNDATION`,
   `BOOTSTRAP_ENABLED` and `PUBLIC_FOUNDATION` absent or false.
   Preserve workspace IDs, remote execution, manual apply, Terraform
   1.16.5, private state, no destroy plans, no triggers, no inherited
   variables and directories `bootstrap` and `foundation`.
2. Verify the HCP and GitHub OIDC issuers and their audiences. If GitHub
   alone is absent, follow [the issuer procedure](#add-a-missing-github-issuer)
   before App setup. For project registration check the
   actual private GitHub subject format, region, resource
   availability, IAM limits, HCP usage and account budget against live
   records. Review the [grants](../templates/production/v1/enrolment/bootstrap/project/policies.tf)
   including visibility of regional log group names. A missing issuer,
   conflicting name, unexpected policy or inadequate scoped session
   requires a separate reviewed change. Keep shared providers and Dev intact.
3. Use the [HCP GitHub App](https://developer.hashicorp.com/terraform/cloud-docs/users-teams-organizations/api-tokens#github-app-backed-vcs-and-api-token-types)
   integration with owner OAuth consent for VCS. Separately install a
   dedicated publisher GitHub App on this private repository only,
   with contents write and metadata read. Verify the installations,
   identities of HCP check and status senders and the HCP owner
   notification user. The publisher App cannot administer the repository.
   Arrange separate, short-lived per-repository installation tokens for
   Actions variable setup. See [provider inputs and rotation](../templates/production/v1/enrolment/bootstrap/README.md).
4. For the first project only, copy the [example inventory](../templates/production/v1/examples/enrolment-inventory.json)
   into the private folder as `inventory.json`. Replace the synthetic
   account, organisation, region, budget, capacity, retired IDs, Dev and
   rehearsal reservations with verified values. Start at generation zero
   with an empty project map. If you have a verified parent zone, supply
   its name and hosted zone ID. Otherwise set `"parent_zone": null` and
   `"zone_id": null` before the first fingerprint. No domain purchase or
   hosted zone is required for registration. For every subsequent
   registration retain the entire accepted inventory, including all other
   projects. Before provisioning DNS, verify ownership and review a
   separate change to bind a deferred zone. Never edit a sealed inventory
   by hand to add a zone.
5. Copy [example setup](../templates/production/v1/examples/enrolment-setup.json)
   as `setup.json` and replace all example values privately. Supply
   the original IAM administrator ARN and alert recipient, current HCP
   usage, other planned growth, selected key and new project. Use a
   unique 3–12 character lowercase alphanumeric key starting with a letter,
   a unique lowercase label in `domain` (the key works even with DNS
   deferred), a free /16 in 10.0.0.0/8, verified peak allocations, the exact
   build subject on `main`, and the reusable publisher pinned to the approved
   full GptClaw commit SHA. Use key version 1. Never put credentials in
   either JSON file. Recheck capacity before every resumed window.

The version 1 project `cidr` is a private address reservation only.
Keep it distinct from Dev, other projects and rehearsal space. It never
selects or creates a VPC. A zero peak means no capacity is allocated for
that service. Neither the label nor any capacity reservation grants
permission to deploy a service. Retain the private record unchanged for
any later reviewed migration to shared infrastructure. Preserve the
existing marker, indexed log group, registry, workspace and project ID.

```sh
python3 -B templates/production/v1/enrol.py preflight /absolute/private/directory OWNER/gptclaw
```

In public GptClaw create the GitHub environment `foundation-registration`
with a selected **branch** rule for `main` only and no tags. This applies
only to temporary account administration. For the initial inventory, set
its environment **variable** `ENROLMENT_INVENTORY_SHA256` to the printed
fingerprint. On later runs compare it with the accepted fingerprint.
Never reset this value to work around a mismatch.

### Prepare new account files without pasting a script

For a first registration with a missing GitHub issuer and deferred DNS,
the [workstation helper](../templates/production/v1/prepare_account.py)
can prepare both private JSON files in step 4 and the account-only part
of step 5. Run it from a clean reviewed checkout. Use a new local folder
outside Git on encrypted storage. Do not run it if an accepted inventory,
retired IDs or an existing deployment already needs to be reconciled.

Replace the example values with the reviewed AWS profile, region, account
suffix, HCP organisation, current usage, other reserved growth, distinct
IPv4 range count and two unused candidate ranges. The example is one
PowerShell command. There is no interactive prompt.

```powershell
py -3.12 -I -B templates/production/v1/prepare_account.py "$env:LOCALAPPDATA\GptClaw\enrolment-055" --profile example --region us-east-1 --organization Example --account-ending 7890 --hcp-used 25 --other-growth 0 --range-count 2 --rehearsal 10.1.0.0/16 --project-range 10.2.0.0/16
```

The helper checks the IAM user, existing budget and alert, the tagged Dev
VPC, all regional VPC IPv4 ranges and headroom for the issuer and first
project. Verify any planned or connected networks outside this regional
inventory separately. It reserves the existing ranges and rehearsal space.
It only checks the project candidate, which belongs in the later project
entry. All application capacity ceilings start at zero. The tool creates
a new owner-only directory and refuses an existing path. On interruption,
inspect any local files privately. Never overwrite a previous registration.

Review the saved account, administrator, monthly amount, recipient and
network reservations against your approved records. Continue with
`enrol.py preflight` from the reviewed main revision before setting the
fingerprint. This preparation never sets a variable or opens access.

## Add a missing GitHub issuer

Skip this section if the compatible GitHub issuer already exists. Leave its
ownership unchanged. Stop on a wrong audience, access denial or uncertain
result. Only a confirmed `NoSuchEntity` for the GitHub provider in the
approved account can justify this separate change. Verify
`app.terraform.io` still accepts `aws.workload.identity`. Check for existing
role trust policies referencing `token.actions.githubusercontent.com`
and resolve any matches before enabling the issuer.

1. Use the initial, complete, generation-zero account inventory from step 4.
   For this window use the same setup format with `"selected": ""` and
   `"project": {}`. Supply the verified account fields, HCP usage and
   reserved growth. Skip the App and product steps. Run the preflight above
   and seal the initial inventory. One additional HCP resource is needed.
   Keep the registration switch off until the window is authorised.
2. On the owner's workstation generate the [session policy](../templates/production/v1/issuer_access.py)
   in an existing private folder. In PowerShell, `$private` is its absolute
   path and `$account` is the verified account ID from the non-root sign-in.

   ```powershell
   $policyPath = Join-Path $private ('issuer-' + [guid]::NewGuid().ToString('N') + '.json')
   $account | py -3.12 -B templates/production/v1/issuer_access.py $policyPath
   if ($LASTEXITCODE -ne 0) { throw 'Check the account and private directory.' }
   ```

   Review the policy privately. It allows the existing foundation IAM
   reads plus creation and tagging of the exact GitHub issuer with the
   administrative tags. It cannot add roles, delete providers or change
   audiences. Use this file as the scope for the approved temporary AWS
   session only. Do not reuse it for project registration.
3. Follow [the access steps](#open-a-bounded-registration-window) below
   without GitHub variable tokens or signing keys. Save `TFE_TOKEN` as a
   sensitive **Environment variable** in bootstrap first. Start the helper
   and enter the owners team token at the hidden prompt. Before transferring
   it to GitHub, the helper reads the two current state versions and checks
   workspace inputs. It does not start a plan. Once the menu appears,
   obtain the short AWS session and save `TF_VAR_bootstrap_session` in
   bootstrap as a second sensitive **Environment variable**. If already
   present, it is also checked before transfer. Both variables must be
   present before selecting `github-issuer`.

   Select `github-issuer` once. The helper reports each dispatch and waits
   for its result. Do not start another run while waiting.
   Expect no changes to the original 14 bootstrap and two foundation
   addresses. In the subsequent bootstrap plan expect **one addition,
   zero changes and zero destroys**. Verify the URL
   `https://token.actions.githubusercontent.com`, only `sts.amazonaws.com`
   as the audience, and tags `ManagedBy=Terraform`, `Scope=administration`.
   Reject imports, other changes or a different issuer. Confirm that
   exact plan through the helper only.
4. Before `ACCEPT`, independently read back the expected issuer ARN,
   audience and tags in the approved account. The helper records ownership
   in the inventory, runs a final bootstrap check with 15 unchanged addresses,
   then closes its window. [Remove temporary access](#close-or-recover)
   immediately. If the check fails, preserve the accepted inventory and
   reconcile by observation. Never recreate, import or delete the provider
   to recover. Recheck HCP usage and retain the new inventory when filling
   in project details in `setup.json` for a separate registration window.

## Open a bounded registration window

Record the project owner, affected systems, reason, scope, UTC deadline
and removal steps privately. Use new credentials for this window. End it
on completion, interruption or earliest expiry, within 90 minutes. Shorter
sessions can require separate windows. Do not replace an input between a
plan and its confirmation.

- Set GptClaw **repository variable** `REGISTRATION_ENABLED=true` only
  during the window. Keep the registration environment free of secrets
  until the helper opens it.
- For bootstrap phases supply a sensitive **environment variable**
  `TF_VAR_bootstrap_session` in `gptclaw-bootstrap` with the temporary
  credentials object for the independently authorised non-root IAM user.
  Scope the session to refresh existing objects and perform only the
  selected phase's changes. The earlier create-only policy cannot do
  this. Review the effective policy and expiry before each phase.
  No administrative AWS credential belongs in GitHub, the foundation
  workspace or the product.
- In the same workspace supply a fresh sensitive `TFE_TOKEN` for the
  consenting HCP **user**. Review its reach across organisations and
  Dev. The helper separately requests a fresh temporary owners **team**
  token at a hidden prompt. This has organisation-wide access. It
  supplies the dispatch credential in `foundation-registration` and
  reads account metadata on the owner's computer. Neither token belongs
  in a product job.
- On the first baseline omit `TF_VAR_github_tokens` and
  `TF_VAR_publisher_keys`. On subsequent registrations supply a sensitive
  JSON map of distinct read-only variable tokens per existing project in
  `TF_VAR_github_tokens` for bootstrap refresh. The project ID is the
  map key. Always omit the signing key except during publisher creation.

```sh
python3 -B templates/production/v1/enrol.py register /absolute/private/directory OWNER/gptclaw
```

The [helper](../templates/production/v1/enrol.py) captures state references,
transfers temporary inputs via standard input and dispatches the
[registration workflow](../.github/workflows/foundation-registration.yml).
Only opaque references and digests appear in public workflow inputs.
The terminal displays the phase. Review the corresponding current HCP
plan privately. Enter `APPLY` only for its exact expected changes.
GitHub Actions confirms that run. Never click apply in HCP. Verify actual
resource IDs, policies, settings and permissions before entering `ACCEPT`
for a changed inventory. The helper advances its fingerprint and private
file. No imports, replacements, deletions, drift or sibling changes are
expected at any phase.

## Follow the stages

| Selection | Expected effect and next action |
|---|---|
| `bootstrap-check` and `foundation-check` | A real no-change plan for each state. Before the first project expect 14 bootstrap addresses with an external or absent GitHub issuer, or 15 after creating it here. Verify both foundation addresses including the unchanged budget and every recipient. Selecting `github-issuer` or `publisher` runs missing checks automatically. |
| `publisher` | At the pause, provide sensitive `TF_VAR_github_tokens` including variable writes for the selected repository, and sensitive `TF_VAR_publisher_keys` as a JSON map from the selected key to its App signing key. Review eight additions. Remove the one-time key input immediately after apply and reduce the setup token to reads. Push only the provisional export using the [private procedure](deploy-enrolled-project.md#prepare-the-private-repository). |
| `connect` | Verify 11 additions for the VCS workspace, settings, notification, role bindings and two deny-only deployment roles with boundaries. Keep the connected export local until initialisation finishes. |
| `initialize` | Confirm one built-in provisional marker against the exact generated VCS commit through Actions. Now push the connected export once. Prove one automatic in-place marker change, terminal HCP feedback and the [failure cases](deploy-enrolled-project.md#check-whether-hcp-can-report-completion). Stop here if the integration cannot supply the evidence. |
| `permit` | The helper compares the registered commit and run to HCP. Verify updates to only three existing foundation policies for the selected ECR ARN. Check the budget grant and all neighbours remain intact. |
| `registry` | Foundation updates admission and adds one immutable, encrypted, scan-on-push repository. Verify the empty registry. Keep image publication disabled. |
| `activate` | Enable temporary variable writes only for the selected repository. Expect 21 additions and two in-place boundary changes. Verify the four grants, build and readback roles, exact project access and private bindings. Keep the active export local until access is closed. |

## Close or recover

1. Enter `close`. The helper attempts to remove `ENROLMENT_REQUEST` and
   `ENROLMENT_HCP_TOKEN` on exit. Disable `REGISTRATION_ENABLED`, revoke
   both HCP credentials and temporary installation tokens at their issuers,
   and remove all temporary bootstrap environment variables. End local AWS
   sign-in and account for any outstanding sessions. Verify removal even
   after an error. If interrupted, use the following cleanup command too.

   ```sh
   python3 -B templates/production/v1/access_window.py close OWNER/gptclaw
   ```

2. Preserve the permanent App integration, managed secret, three sets of
   workspace state once connected, AWS dynamic bindings and inventory
   fingerprint. Record actual closure times and check Dev. If active,
   proceed to [deployment by push](deploy-enrolled-project.md#deploy-by-pushing-the-release-branch).
3. If the initial workstation check fails before transfer, revoke the
   temporary tokens and follow the same cleanup procedure. No plan was
   dispatched by that check. After a dispatched failure, check GitHub and
   both private run histories. Confirm an absent run independently before
   starting a fresh authorized window. Do not replay the failed dispatch.
   A zero temporary GitHub input count does not prove HCP token revocation.
4. For a missing response, freeze publication. Compare local
   `request-*.json`, `.review`, `proposed-*.json` and `result-*.json` with
   the private HCP history, current inventory, GitHub fingerprint and
   actual resource metadata. For an unexpired original request on the same
   control revision and inventory, open fresh authorised observation access
   and use the local request reference. Close access again afterwards.

   ```sh
   python3 -B templates/production/v1/enrol.py observe /absolute/private/directory OWNER/gptclaw --request REQUEST_ID
   ```

   Observation never sends an apply. If the GitHub fingerprint advanced
   before local file replacement, compare it with the proposed inventory
   and the original request. Verify the exact applied resources and receipt
   independently. Restore the matching accepted file from that proposal
   only after reconciling both copies. Never overwrite a changed remote
   fingerprint. Treat an expired request, a pending
   confirmation, a partial apply or disagreement between records as
   unresolved. Reconcile with a reviewed corrective plan through Actions
   and HCP before proceeding. Never retry an uncertain write, force unlock,
   edit state, delete retained resources or broaden grants after a denial.
   Include any retained secret charges when reporting a stopped enrolment.
