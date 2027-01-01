# Continued administration on HCP Terraform Free

This [SPEC-055](../../../../../docs/055-project-enrolment/spec.md) root
continues the existing administrative state. The Actions packager supplies
the complete reviewed configuration, including a static GitHub provider
alias per private repository. Never point this directory alone at a live
workspace.

The project owner controls branch permissions. An owner push to
`release/production` runs the pinned reusable publisher with a read-only
built-in token. A separate GitHub App for each private repository publishes
the reviewed Terraform files to `terraform/production`. HCP watches
`product/` on that output branch after the initial run. A direct write to
the output branch can trigger HCP without the publisher. Verify all writers,
integrations and both branch tips before connecting. Freeze deployment on
any unexpected push and reconcile the commit, HCP run and cloud inventory
before approving repairs.

| Stage | Added addresses | Effect |
|---|---|---|
| Empty registry | 0 | Preserve the fourteen administrative addresses and budget grants. |
| Optional GitHub issuer | 1 | Only when missing, create the shared STS issuer in a separate account-only window. Retain the managed address in later phases. Leave externally owned providers as read-only lookups. |
| Publisher | 8 | Add one bounded publisher role and grant, one secret and version, and three non-secret repository variables. |
| Connected | 11 | Add the private VCS workspace and project, settings, notification and three dynamic environment variables. Give the two phase roles deny-only boundaries and no grants. |
| ECR | 0 | After the inert proof, update only the three foundation policies to include the approved ECR ARN. The foundation owns repository creation. |
| Active | 21 | After registry readback, update two boundaries in place. Add four grants, build and readback roles with their own boundaries, and thirteen additional non-secret repository variables. |

## Temporary setup access

Supply separate expiring credentials in sensitive `TF_VAR_github_tokens`
in the administrative workspace, keyed by project ID. Verify the exact
repository and minimum permissions. The selected repository needs metadata
reads and Actions variable writes at publisher setup and activation.
Existing neighbours and other stages need only metadata and variable reads.
No repository administration, branch changes or contents writes are
required for these bindings.

For the publisher stage only, supply the new App signing key in sensitive
`TF_VAR_publisher_keys` in the administrative workspace, keyed by the one
new project ID. Verify its fingerprint privately. Never send the key to
chat, GitHub Actions inputs, a repository or a product workspace. Terraform
uses ephemeral variables and a write-only AWS secret version. Subsequent
refreshes omit this input and preserve generation one. Stop if Terraform
proposes a write to a retained version or any unexpected neighbour change.

Revoke temporary credentials at their issuer, remove workspace copies
including the one-time key input and verify closure on completion,
interruption or expiry. Record the owner, reason, affected systems,
UTC expiry and actual removal privately. The installed publisher's signing
key stays in its own secret. Routine releases need no setup credentials.

## Signing key replacement

Generation changes are outside normal enrolment. Freeze releases first.
On suspected exposure, immediately [suspend the affected installation](https://docs.github.com/en/apps/using-github-apps/reviewing-and-modifying-installed-github-apps),
revoke outstanding installation tokens, retire the compromised key and
investigate branch tips, runs and publication records. For planned renewal,
[verify the new signing key](https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/managing-private-keys-for-github-apps)
against the same dedicated App. Use a separately reviewed maintenance
change through Actions and HCP to create a new write-only version in the
same secret, preserving protected addresses and accounting for changes to
the current version label. Never copy state or edit AWS directly.
Verify the App identity with the new version, revoke the test token, retire
the old key in GitHub and confirm it fails authentication. Remove temporary
inputs and recheck the project and its neighbours before resuming releases.

## Offline verification

After the pinned backend-free init, validation and mock tests, run
`python3 -B scripts/test-enrolment-aliases.py` from the repository root.
The check uses the initialized provider mirror and temporary mock state.
It verifies the administrative baseline, expected changes through both
registrations, keyless refresh and an unchanged first project when the
second is added. Live GitHub access, HCP completion and cloud permissions
still require private evidence.
