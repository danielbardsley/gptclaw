# Production launch kit v1

For an empty account foundation on HCP Terraform Free, start with
[initial setup](initial/README.md). It establishes trust and an account
budget only. To continue those two states, see [project registration](../../../runbooks/register-production-project.md)
and [deployment by push](../../../runbooks/deploy-enrolled-project.md).
This [SPEC-055 profile](../../../docs/055-project-enrolment/spec.md) is in
review. Live enrolment requires separate authorisation. It covers only a
service log group and revision tag. The wider service workflows below
have different prerequisites.

Use this pattern to build a new public deployment from reviewed application
source. The EC2 development instance, preview address, volumes, credentials and
captured messages stay private. Every production asset, including DNS, service
revisions, static objects, jobs and recovery targets, goes through committed
Terraform → GitHub Actions → HCP Terraform → the provider.

## Where to start

One trusted operator can [manage the account foundation from public GptClaw](sole-operator.md#manage-the-foundation-from-public-gptclaw)
using [`foundation.yml`](../../../.github/workflows/foundation.yml).
Keep product repositories private. The only public request record is
an opaque ID and fingerprint. Private foundation inputs are sealed and
bound through administrative Terraform. No new repository is needed.
The [sole-operator procedure](sole-operator.md) specifies the credentials,
build evidence and release record. It needs no GitHub environment reviews,
required checks, signing or artifact attestations. Every writer must be trusted with deployment
credentials. Both profiles use the same remote Terraform and policy path.

The following table lists the **reviewed profile** for independent reviewers.

| Owner | Adopt from the same reviewed kit revision |
|---|---|
| Independent administrator | [Bootstrap](bootstrap/README.md) plus the policy file from the same revision in the existing administrative Terraform pipeline |
| Account operator | [Foundation](foundation/README.md), `launch.py`, `release.py` and [launch workflow](workflows/launch.yml) in one dedicated management repository |
| Product operator | [Product](product/README.md), `launch.py`, `release.py`, `probe.py`, the launch workflow and one build profile per product repository |
| Web or API owner | [Pilot](pilot/README.md) and [container build](workflows/build.yml). The pilot uses a controlled tester allowlist, PostgreSQL and optional outbound SES delivery. Review the [mail variants](mail/README.md) for receiving or replies. |
| Static site owner | `static_candidate.py`, [static build](workflows/static.yml), `static-files.json` and public bytes under `product/public/`. Omit the pilot. |

Use a reviewed Git tree export of tracked files, including the provider lock
files and executable modes. Keep paths relative to this directory at the
adopting repository root. Install the release template at
`.github/workflows/launch.yml` and the selected build at
`.github/workflows/build.yml`. These templates remain inert in GptClaw.
The separate public workflow can run only the foundation. For the reviewed
profile protect `main`, workflow and Terraform review, required product checks
and environments before any dispatch. Keep foundation credentials exclusively in the management
repository. Each project uses a distinct repository and a workspace per target.
Check support for [GitHub artifact attestations](https://docs.github.com/en/actions/concepts/security/artifact-attestations)
and independent environment reviewers on the selected repository plan.

For a project with engineering bundle 1.3.0, preview both portable skills with
`python3 .agents/materialize-skills.py --capability production --check` and
review the proposed files before using the local materializer's `--apply`.
This copies guidance only. The readiness skill ships six runbooks. Start with
assessment and use release promotion for an authorized product operation.

## Exercise the records offline

The commands below use the reviewed profile. For a sole operator, use
[`check --single-operator` and the corresponding record](sole-operator.md#prepare-a-container-release).

From this directory with Python 3.12, run the synthetic examples.

```sh
python3 -B launch.py scan pilot
python3 -B launch.py assess examples/launch.json --source pilot
python3 -B launch.py assess examples/static.json --source product/public
python3 -B launch.py inventory examples/launch.json
python3 -B launch.py inventory examples/launch.json --observed examples/observed.json
python3 -B launch.py fingerprint examples/config.json
python3 -B launch.py check examples/release.json
```

The examples use dummy accounts, fixed timestamps, simulated gates and
invented provider identities. They do not authorize anything. The static
example covers the assessment. [Static file entries](examples/static-files.json)
show how to declare each public path, lowercase SHA-256 and MIME type.
The source scanner reports common development dependencies by path and file
hash. It skips hidden files, tests and unrecognized languages. Inspect actual
storage, configuration, client bundles, dependencies, routes and traffic too.
Remove findings or explain each retained use with its exact hash and owner.

## Prepare a product change

1. Complete enrollment. Copy only this target's non-secret registration into
   `environments/<target>/config.json`. Use `staging` or `production`.
   Fill in the [product inputs](product/variables.tf) with explicit `traffic`
   and `mail`. Keep secrets out of all records. Confirm a reviewed services
   and cost allocation with the foundation operator.
2. Adapt the pilot, contract, routes and tests together. Both container
   profiles verify the application and scan the immutable registry image.
   The reviewed profile also requires branch checks and attests image and
   manifest. For a static site use the reviewed profile and commit
   `static-files.json` at the root. Its workflow checks every entry against
   the tree and attests the manifest.
3. Copy the exact `candidate.json` bytes from the successful build into
   the target directory without reformatting. Verify the original build run
   for a sole operator or the attestations for the reviewed profile. Check
   source SHA, tests and digest. Use the same manifest for staging and
   production. Container slots take the digest. A static release takes the
   same map under `release.static_files`. Any source tree change requires a
   new candidate. For recovery restore the approved tree and manifest together.
4. In that directory adapt [launch.json](examples/launch.json) and
   [release.json](examples/release.json). Use `assess` for `plan_sha256`
   and `fingerprint` on the configuration for `config_sha256`. Hashing uses
   sorted compact JSON via `launch.digest`. Run `inventory` for the exact
   resource instance list. Asset keys are `null` for a singleton, a number
   for count or a string for for_each. List every planned deletion and
   replacement in `replacements`, including removed migration jobs. Preserve
   retained resources. Never import an undocumented asset to pass a check.
5. Record fresh history, evidence references, numeric thresholds and scoped
   effects. An empty target needs independent verification, no previous
   deployment, closed traffic, mail off and a tested withdrawal procedure.
   Treat a previously provisioned database as retained and require a verified backup. Use the product procedure
   for scheduled initialization and its separate follow-up. Use `rehearse`
   for closed startup and then restricted staging, `upgrade` for an inactive candidate and `cutover`
   for a reviewed switch. Keep `withdraw`, `recover` and `retire` as separate
   decisions. Production requires evidence for the exact rehearsed digest.
   The offline `check` validates shape. An operator verifies all evidence
   and obtains the project owner's approval for the actual effects.

## Dispatch and observe

Provide `operation` and the reviewed `request_id` of 8–64 lowercase letters,
digits or hyphens, starting with a letter or digit. Use a fresh opaque ID for
each new plan. For GptClaw's [foundation workflow](sole-operator.md#manage-the-foundation-from-public-gptclaw)
omit `target`. For `launch.yml` provide `target` as well.

- **Plan** with no `run_id`. Capture GitHub and HCP run IDs. Review the
  refresh, complete inventory, security boundaries, cost, active digest,
  drift, replacements, public effects and recovery in the protected system.
  The HCP configuration contains only root declarations, the lock file,
  the foundation policy when applicable, non-secret inputs, the review contract
  and declared public bytes. No state or saved plans enter Git.
- **Apply** with the exact reviewed HCP `run_id`, request and current main
  commit. The sole operator dispatches this step personally. In the reviewed
  profile confirm the independent environment review names those inputs.
  The adapter checks current main, the downloaded configuration, the mandatory
  HCP policy outcome and the current run again before confirmation. Product history
  and the run must each be at most one hour old. Reconcile and discard an
  obsolete plan through the authorized operator procedure before replanning.
- **Observe** the same request after interruption. Supply its run ID if
  known. The adapter checks at most 30 times with ten-second intervals.
  A timeout or ambiguous receipt requires investigation. Never resubmit
  on an unknown outcome. An applied result still needs verification.

Compare authorized non-secret observations with the [inventory format](examples/observed.json).
Include each instance's unique provider reference, creating GitHub and HCP run
IDs, workspace and launch-plan hash. Use qualified references when provider
IDs alone repeat. Review independent provider inventory for unmanaged assets
and reconcile after each change and at the agreed drift review interval.

From the approved external tester network, after restricted access is
authorized, use the approved configuration fingerprint in this command.

```sh
python3 -B probe.py staging --slot blue --approved-config-sha256 "$APPROVED_HASH"
```

Omit `--slot` for static sites. Verify the default route independently of
the slot selector. Exercise the real browser journey, recipient inbox,
access denials, origin isolation, stop switch, alarms and recovery. Record
observed service and data outcomes, remaining risk, costs and owner decision
in the release handover. Hold launch on a missing prerequisite or mismatch.
No live environment has been qualified by the examples.
