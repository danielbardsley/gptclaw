# Manage the bundled template catalogue

Use the reviewed installed `gptclawctl` or the repository's `scripts/gptclawctl`.
Provider 1.3.0 adds catalogue schema 1. Discovery reads bundled metadata/assets;
it does not fetch packages, execute a project or start containers.

```bash
gptclawctl templates list
gptclawctl templates show --template nextjs --template-version 1.0.0
gptclawctl new my-app --template nextjs --template-version 1.0.0
```

Both selection flags are required together. Omitting both uses the catalogue's
exact default. Unknown IDs/versions and ranges fail without fallback. `new`
creates source only; use the existing [private app workflow](manage-private-apps.md)
for validate/test/start and the returned private URL. The catalogue started with one Next.js web release. Later versioned extensions
add Python APIs, web/API groups, PostgreSQL groups and Expo sources. Catalogue v6
adds the initial stateless [Fastify TypeScript API](manage-typescript-apis.md)
under SPEC-035. Static-site and CLI templates remain unsupported.

The runtime marker `.gptclaw/template.json` retains its legacy meaning. The new
`.gptclaw/template-release.json` records the original release ID/version/digest;
it does not lock current app source to starter bytes. Existing marker-only apps
retain unknown release provenance and run without automatic source migration.
Exact toolchains and dependencies retain their [toolchain](manage-project-toolchains.md)
and [dependency](manage-project-dependencies.md) workflows. A supported subsequent
toolchain change does not rewrite creation provenance.

## Adding a release or changing the default

Submit a reviewed repository PR. Add assets at
`templates/apps/releases/<id>/<version>/` and a descriptor in
`config/templates/v1.json`; its shape is defined by
`schemas/templates/v1.schema.json`. Record source/output mappings, SHA-256 of
all listed files, exact supported toolchain reference, stack/compatibility and
limits. Generation performs only the three fixed identity substitutions into the
manifest: project ID, display name and base path. No hooks or template expressions
execute. Each release is bounded to 100 files, 2 MiB per file and 8 MiB total;
the catalogue/schema inputs are bounded to 256 KiB. Release IDs and versions are
bounded to 48 characters; paths to 200. New output names must avoid reserved
metadata/cache/credential paths and directory/file collisions.

Compute the descriptor digest with `project_templates.digest` over its canonical
JSON object excluding `digest`. Validate using the prepared manifest environment:

```bash
.venv-manifest/bin/python scripts/check-template-releases.py --baseline main
.venv-manifest/bin/python scripts/tests/test_project_templates.py
```

The baseline comparison rejects mutation/removal of published releases, even if
the author recomputes hashes. CI compares against the PR base or preceding main
commit. Change content, compatibility or substitutions by adding a new exact
release. Change the catalogue default in a separate reviewed edit without changing
old descriptors. Update shared toolchain support through its own reviewed registry;
other stacks need their runtime/schema specification before registration.

Run repository checks and the actual generated app quality checks. Include release
selection, private route/health, independent-app preservation and owned cleanup
acceptance; a fixture release does not prove support for a new real stack.

## Failure recovery and rollback

Generation uses a same-destination lock, an exclusive sibling
`.gptclaw-create-<operation-id>` staging directory and Linux atomic no-replace
publication. A concurrent creator cannot overwrite even an empty destination.
Failures after staging return `retained_staging`; hard interruptions may leave a
staging directory without a result. Staging is never a complete published app.
No automatic recursive cleanup or adoption is performed. Reconcile an exact
operation-owned staging path and its contents before an explicitly scoped cleanup;
never remove a project destination or infer ownership solely from its name.
If the destination does not exist, a fresh request may generate a new stage;
if it exists, inspect it and do not retry with replacement behavior.

Installed immutable provider snapshots contain their own catalogue and assets.
The reviewed provider-refresh path changes future command resolution without
rewriting existing apps or automatically restarting them. Retain prior snapshots
and use that path to select a reviewed prior provider for rollback. A provider
cannot support releases absent from its bundle: unknown provenance fails rather
than selecting the default. Rollback to a pre-catalogue provider has no provenance
validation capability and must be reviewed for the apps involved. Retain their
source/state and avoid automatic service restarts. Template upgrades are explicit
reviewed source changes; there is no automatic template migration command.

## Python-backed native notes

The [October 21 certifi patch](../docs/021-template-catalogue/certifi-security-patch-2026-10-21.md)
adds exact `fastapi`, `notes`, `notes-postgres` and `fastapi-postgres` releases
at 1.0.1 with certifi 2026.10.19. Select these versions for new Python fixtures;
their original 1.0.0 releases remain immutable and retain the reported advisory.
An installed provider must bundle the new releases before it can create or
validate their provenance. This maintenance does not install a provider or
upgrade existing applications. The default Next.js selection is unchanged.

SPEC-036 adds explicit `fastapi-postgres@1.0.0` and `expo-notes@1.0.0` catalogue-7
releases. The Python backend has API/DB only; the native notebook uses a separately
validated development binding. Neither changes the default selection or published
releases. See [mobile backend operations](manage-mobile-backends.md); physical
Android acceptance and provider installation remain separate evidence.


## Engineering standards at creation

Both planning bootstrap and application `new` now copy the versioned
[engineering bundle](../templates/projects/engineering/README.md) and complete
specification skill. Root guidance links to project-local `docs/engineering/`. Application creation
also adds the local planning index and empty feature catalogue; existing
application documentation indexes are extended rather than replaced. Planning
headings substitute the project title; provenance hashes record the resulting
project-specific bytes. This is an explicit identity substitution alongside the
existing manifest identity fields.
Planning bootstrap requires a reviewed source revision containing the full bundle;
it records the source commit, bundle version, source paths and output hashes in
`docs/bootstrap-provenance.json`. Application creation adds a separate guidance
layer with `docs/starter-guidance-provenance.json` (version, source paths, copied
hashes and final root-guidance hash). `.gptclaw/template-release.json` continues
to identify the exact original application release; published releases are not
rewritten. Provider packaging includes the same helper and resources.

When the stack is selected or extended, read all applicable standards and map
their requirements to concrete design/tasks and local/CI checks. Record explicit
adaptations with owner and review status. A copied reference is not proof of
client loading or gate execution. Planning projects do not acquire executable
configuration or installed tools just by receiving standards. Template examples
are not product requirements.

Guidance bundle updates increment `templates/projects/engineering/VERSION` and
ship through review with resource/completeness tests. Keep the fixed inventory in
`project_guidance.py` in step with added files. The release gate also rejects
committed application starter files absent from the catalogue copy inventory,
so adding a standard cannot silently leave it out of generated applications.
When changing language standards for a new application release, review the shared
bundle and applicability index too; preserve historical published releases. New default guidance affects future
creation only; existing projects, including Dogstats, require separate adoption.
An installed provider keeps its bundled revision until a reviewed provider update;
source changes alone do not update that installation. Roll back with a reviewed
revert/provider selection, retaining all independently created projects.

## Applicable local skills and delivery priorities

Creation adds a versioned guidance layer without editing published releases.
Every project receives specification, journey-verification and acceptance/handover
skills plus working-journey steering. Reviewed web/API/static/group providers add
runtime-operation; Expo Go providers add Android operation; development-build
providers also add native-preview delivery. Selection follows explicit provider
capabilities, never a project name. No tool installation or service start is implied.

Planning bootstrap accepts repeatable `--capability runtime`, `--capability android`
and `--capability native-build` (requires android). Omit flags for an unknown stack.
Generated `docs/engineering/skills.md` documents the local command to add applicable
skills when the stack is selected. For example, from the generated project root:

```sh
python3 .agents/materialize-skills.py --capability runtime --capability android --capability native-build --check
python3 .agents/materialize-skills.py --capability runtime --capability android --capability native-build --apply
```

The recorded local bundle is sufficient offline. Preview validates before writing;
apply adds only missing selected package files, records current selection hashes
and leaves creation provenance as a historical snapshot. An unchanged retry is a
no-op. Adapted active skills, unknown collisions, unsafe paths and partial-operation
markers stop materialization and require a reviewed diff/recovery; no overwrite
or repair mode exists. Preserve local adaptations, unrelated skills and generated
projects when rolling back source. Existing projects require separate adoption.
Client discovery and actual runtime/device acceptance remain separate evidence.

## Production skills

Engineering bundle 1.3.0 adds an explicit `production` capability. Planning
bootstrap accepts `--capability production`. Catalogue creation leaves both
production packages inactive for every application family. From either kind
of generated project, preview the additions and review the intended paths.
Apply only for an authorized adoption.

```sh
python3 .agents/materialize-skills.py --capability production --check
python3 .agents/materialize-skills.py --capability production --apply
```

Review the two complete packages and updated selection hashes in a project
PR. In a fresh session start with [assessment](assess-production-readiness.md).
The copied readiness skill includes all six operator procedures. The release
skill includes its product contract and release record. No provisioning,
workflow installation, exposure or release follows from materialization.

For projects without this capability, prepare a reviewed adoption diff from a
pinned source. Compare paths and contents against both local packages before
adding missing files. Keep project adaptations, creation provenance, unrelated
skills and older local materializers intact. Do not replace a helper or bundle
in isolation. Record the selected source revision, added file hashes, reviewed
differences and local link checks. Verify discovery in a fresh supported client.
