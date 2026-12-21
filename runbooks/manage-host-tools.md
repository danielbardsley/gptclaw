# Manage the development host tool profile

[SYS-004](../docs/015-host-tool-profile/spec.md) owns the
[profile](../infra/dev-host/host-tools.json),
[structural schema](../infra/dev-host/host-tools.schema.json) and
[strict validator/adapters](../infra/dev-host/lib/host_tools.py).
The profile declares intentional bootstrap dependencies. Ubuntu also manages
transitive packages. [SYS-001](../docs/014-rootless-container-toolchain/spec.md)
owns Podman configuration and runtime checks.

## Validate and review a change

Run these offline checks from the checkout as `forge`.

```sh
python3 -B infra/dev-host/lib/host_tools.py validate infra/dev-host/host-tools.json
python3 -B scripts/tests/test_host_tools.py
```

The read-only validator checks types, duplicate keys, ownership, source,
identity and version selection before every bootstrap phase. Run the full
repository checks in the [prepared manifest environment](../docs/project-manifest.md#setup-and-validation).

| Field | Version 1 contract |
|---|---|
| `schema_version` | Integer 1. |
| `target` | Ubuntu 24.04, amd64. Infrastructure selects the AMI. |
| `components` | 1–100 records with no unknown fields. |
| `id` | Unique lowercase identifier starting with a letter, up to 64 characters. |
| `purpose`, `owner` | Nonempty bounded text describing the purpose and capability owner. |
| `adapter` | One of `apt`, `ssm`, `aws-cli`, `tailscale`, `cloudwatch` or `codex`. |
| `identity` | `forge` for Codex and `root` for other adapters. |
| `source` | Fixed adapter source. Each direct download requires its exact versioned HTTPS URL. |
| `package` | Unique Debian package name for apt, null for specialized adapters. |
| `version.policy` | Apt accepts `distribution` or `exact`. SSM requires `distribution`. All four downloads require `exact`. |
| `version.value` | Exact selected version, null for distribution-managed tools. |
| `version.sha256` | Lowercase SHA-256 of each download, null for apt and SSM. |
| `version.exception` | Always null. The validator rejects channel policies and exception records. |
| `verification` | Fixed `<adapter>-version` rule. Arbitrary commands are forbidden. |

Review each addition with its consumer, purpose, installation identity, source
and verification rule. Keep a single installation list in the profile. Missing
apt packages must resolve to the approved Ubuntu Noble archives. A foreign
origin or unavailable version blocks installation. OS security updates remain
enabled under the existing OS policy.

## Review the image and update pins

Check the proposed Ubuntu AMI for exactly one preinstalled
[SSM Agent snap](https://docs.aws.amazon.com/systems-manager/latest/userguide/agent-install-ubuntu-64-snap.html).
Record the resolved AMI ID and observed agent version. Bootstrap checks that
`snap list amazon-ssm-agent` reports `aws-snap-publisher` and the version
matches the agent binary. A missing snap, a competing service or a failed
probe blocks provisioning. Review image selection and recovery access before
retrying. Bootstrap has no SSM download fallback. The image and its snap
refresh policy determine the observed version.

For a release change, download the proposed exact artifact into an isolated
temporary directory over HTTPS. Inspect it without running it. Use the checks
below before recording `sha256sum` of the original archive or package.

| Component and selected version | Review before updating |
|---|---|
| AWS CLI `2.37.11` | Select the [versioned Linux x86-64 ZIP](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-version.html). Verify its detached `.sig` against the AWS CLI signing key and fingerprint. |
| CloudWatch Agent `1.300073.2b1889-1` | Verify the Ubuntu amd64 deb and its matching [AWS signature and signing-key fingerprint](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/verify-CloudWatch-Agent-Package-Signature.html). Keep `-1` in the Debian package version and omit it from the release directory in the URL. |
| Tailscale `1.104.6` | Verify the [Noble InRelease](https://pkgs.tailscale.com/stable/ubuntu/dists/noble/InRelease) with the trusted Tailscale keyring using `gpgv`. Check its SHA-256 for [amd64 Packages](https://pkgs.tailscale.com/stable/ubuntu/dists/noble/main/binary-amd64/Packages), then the selected deb against the matching package record. Bootstrap installs the verified deb directly without a repository installer. |
| Codex `0.177.3` | Compare the full `codex-package-x86_64-unknown-linux-musl.tar.gz` with the asset digest for the selected [OpenAI release tag](https://api.github.com/repos/openai/codex/releases/tags/rust-v0.177.3). Inspect the package manifest, `bin/codex`, helper binaries and resources. Preserve the standalone layout and install only as `forge`. |

Use `gpg --verify SIGNATURE ARTIFACT` for each AWS download and
`dpkg-deb --field PACKAGE.deb Package Version Architecture Depends` for each
deb. Reject an unexpected signer, architecture, version, layout or digest.
Update the profile URL, exact version and SHA-256 together. Include sanitized
verification evidence, adapter changes if needed and regression tests in the
same PR. Bootstrap checks the pinned digest before extraction or installation.
A missing artifact or mismatch stops the phase without substitution.

## Temporary existing-channel exceptions

The project owner approved the five former channels for SSM, AWS CLI,
Tailscale, CloudWatch Agent and Codex through November 1, 2026, and again
**December 11–18, 2026, inclusive (America/New_York)** for Android runner
access recovery. The intervening period had no approval. The December
approval expired on December 18 and blocked the old profile from December 19.
The image check and four download pins retire those exceptions. No approval
was renewed. This source change authorizes no deployment or live upgrade.

## Provisioning and receipt

Terraform embeds the profile and standalone helper from `infra/dev-host`, along
with the deployment Git revision, into cloud-init. They are inside the existing
remote configuration upload boundary. Cloud-init writes root-owned configuration
and helper files. Only the installed root bootstrap context may provision tools.
Python 3 on the Noble base image is a prerequisite before any package operation.

Bootstrap clears old success markers before checking the parser or profile.
Package installation stays in its existing phases. Service setup and the
independently pinned AGENTS installer retain their existing ownership. Installed
matching tools are verified without reinstallation. Incomplete/mismatched state
fails with a bounded diagnostic. Preserve existing files and package state.

The final phase rechecks every component before atomically publishing
`/var/lib/gptclaw/host-tools.json`. It contains schema version, canonical profile
SHA-256, deployment revision, target, observation timestamp, component versions,
identities, policy and verification status. The completion marker references the
same digest and revision. An error removes both success markers. AWS CLI
installation uses a subprocess-only umask of 022 so `forge` can read and
execute the root-owned tool. The rest of bootstrap keeps umask 027. Final
verification runs the canonical AWS executable as `forge` and checks the same
version before publishing success. A receipt describes provisioning time only.

Inspect an authorized host with read-only commands.

```sh
cat /var/lib/gptclaw/host-tools.json
cat /var/lib/gptclaw/bootstrap-complete.json
python3 /usr/local/libexec/gptclaw-host-tools validate /etc/gptclaw/host-tools-profile.json
systemctl status gptclaw-bootstrap.service
```

Compare the digest with validation of the reviewed repository profile and the
revision with the protected deployment. Avoid environment dumps, authentication
files and raw installer output. Helper failures intentionally suppress upstream
output that may contain sensitive data. Use the phase and failure reason for a
scoped diagnosis. For missing versions, installation conflicts, unavailable
user access or integrity failures, correct the reviewed image, profile or
adapter. Never override the gate with a local install or permission change.

## Checks, deployment and rollback

Run `./scripts/check-repository.sh` in the prepared environment, shell syntax for
changed scripts, Git diff checks and the pinned Terraform format/validate/test
commands from repository guidance. The offline suite uses fake installers and
task-owned temporary files. Terraform tests mock AWS and use local cloud-init.
The rendered compressed payload must fit EC2's 16 KiB decoded user-data limit.
Do not run provisioning phases to test them on the active host.

[Compute lifecycle rules](../infra/dev-host/compute.tf) ignore AMI and user
data drift on the existing instance. Merging a profile change leaves the
running host unchanged. Any replacement requires the project owner's
specific authorization, a reviewed protected plan, a maintenance window,
quiesced writes and a suitable recovery point. Follow
[host recovery](recover-dev-host.md) through committed code, GitHub Actions,
HCP Terraform and AWS. Preserve the protected volume and identities. After
replacement, verify SSM, private SSH, the filesystem UUID, project ownership
and matching receipts. Record CI, deployment and acceptance separately.

Retirement removes future provisioning intent. Review consumers and tests
without uninstalling live packages. For rollback, verify the previous image
and artifacts are available and still meet policy. An expired profile cannot
serve as a rollback target. Prepare a reviewed alternative if necessary and
use the same protected pipeline. A code revert cannot restore the root disk.
