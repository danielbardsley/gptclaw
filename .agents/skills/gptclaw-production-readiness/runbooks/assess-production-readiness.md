# Assess a private application

The project owner selects the repository, source revision, audience, principal
journey and target environment. A reviewer can complete this assessment
offline. Record an observation date and the allowed age of evidence. Mark
unknowns with the responsible owner, next check and deadline.

## Map the current application

1. Inspect manifests, actual route registrations, OpenAPI, browser and mobile
   bindings, jobs, storage and tests. Compare with an authorized preview
   observation. Record configuration **names** only. Preserve private EC2
   ingress, development data, captured mail and existing clients.
2. For each dependency record development behavior, production replacement
   or justified omission, owner and proof. Search for demo data and routes,
   permissive access, private hostnames, project prefixes, localhost URLs,
   test keys, stubs, fake inboxes, filesystem writes and in-memory queues.
   Include OAuth callbacks, scheduled work, payments and webhook signatures.
   Remove demos through a reviewed product change and check the rendered UI
   and exposed routes. Preserve required support endpoints.
3. For example, a web receipt needs a public authenticated API, persisted
   rows, an email sender and a sign-in return URL. A static export with no
   user data may need only a private object origin, distribution, certificate,
   DNS, logging and controls. Document omissions explicitly. A mobile API
   profile stays separate from the private development binding and signing.

## Prepare three product records

| Record | Required decisions |
|---|---|
| Launch plan | Journey, route and client matrix, identity and user isolation, data classes, retention, abuse limits, dependency mapping, support owner, risk review and cost estimate. Set capacity, latency, error, backup, recovery time and allowable data loss limits. Include alert destinations, observation window and withdrawal criteria. |
| Inventory | For every asset include project, environment, region, provider, account, Terraform root and address, workspace, authorized workflow, protection and retirement policy. Add creation run IDs and observed identity as evidence becomes available. Include static objects, third parties, secrets by reference, migration jobs, mail and recovery resources. |
| Release record | Tie the plan revision and configuration digest to release source, evidence, candidate digests, migration fingerprint, observed history, rollback or withdrawal, authorization and operation IDs. Keep proposed actions separate from dated results. |

Every production asset requires committed Terraform initiated by GitHub
Actions with remote HCP Terraform execution. Check provider support and
shared dependency ownership. A manual resource followed by an import cannot
qualify. Missing management trust, unsupported assets, unowned state or a
shared development credential block readiness.

## Check a reviewed v1 kit

From the product root use Python 3.12 and the reviewed local `launch.py`.
Keep each target's approved `config.json` and `release.json` in
`environments/staging/` or `environments/production/`. Each directory also
holds its own `launch.json` with asset inventory and
the original `candidate.json`. Use the matching target and actual application
directory in place of `pilot` (`product/public` for static sites). The files under
`examples/` are synthetic. Never substitute them for observed evidence.

```sh
python3 launch.py assess environments/staging/launch.json --source pilot
python3 launch.py inventory environments/staging/launch.json
python3 launch.py inventory environments/staging/launch.json --observed observed.json
```

Check the release record for the [enrolled profile](manage-production-projects.md).
These commands use the generic kit. For a product adapter use its documented CLI.

- **Reviewed** uses `python3 launch.py check environments/staging/release.json`
  and requires the attested manifest.
- **Sole operator** uses `python3 launch.py check --single-operator environments/staging/release.json`.
  Omit `gates` and `evidence.attestation`. Set `evidence.build` to the original
  successful GitHub run ID as a decimal string. Keep test and scan evidence.
  Production and cutover require the rehearsed digest in `evidence.rehearsal`.

Run only commands with available, sanitized inputs. Compare observed inventory
after provisioning. Resolve findings against source, dependencies and
behavior even if the checks pass. Without the kit, prepare the same review
manually and mark executable checks unavailable.

Hand the reviewed plan, gaps, cost, owners and dated evidence to the project
owner for [registration](manage-production-projects.md) and
[rehearsal](rehearse-production-launch.md). This assessment makes no changes.
