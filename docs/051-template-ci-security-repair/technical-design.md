# TDD-051: Patched successor releases and explicit CI retirement

[Spec](spec.md) · [Tasks](tasks.md). Owner: project owner.

Copy the ten failing current release families to 1.2.0. Upgrade Next.js within
16.4 and Python filelock/virtualenv to patched compatible versions. Refresh only
the vulnerable mobile transitive graph while preserving the exact SDK profile.
Remove obsolete mobile exception entries once their findings are resolved.
Reseal only unpublished successors and append catalogue records; keep historical
records and release files byte-identical. No installed provider changes.

Maintain an explicit retirement ledger keyed by exact release with successor and
reason. Matrix enumeration validates it, retains generation coverage for retired
releases and executes every active quality/static release. Do not automatically
retire an arbitrary release because a newer one exists. Update legacy integration
helpers to exercise reviewed successors and expose redacted bounded failure logs.

CI-001 maps to dependency audit, frozen restore and generated full/negative gates;
CI-002 to ledger validation and matrix regression tests plus baseline immutability;
CI-003 to private application integration jobs and diagnostic regression tests.
Run focused tests and the prepared offline repository checker. Use pinned rootless
containers for language commands; retain release-age policy and no install hooks.
Rollback uses a reviewed revert, preserving existing project data and releases.

## Mobile compatibility and package-age disposition

The current Expo CLI still declares Zod 3.25.76 and node-forge 1.4.0. A compatible
range refresh alone does not remove their high findings. Successors use only the
reviewed exact workspace overrides `node-forge: 1.4.1` and
`zod@3.25.76: 4.6.7`; other override keys/values and non-mobile use fail policy.
The direct Expo SDK/native profile remains unchanged. Zod is a major transitive
change: acceptance requires SDK checks, both exports, tests and native integration
jobs; do not infer compatibility from audit success.

The project owner owns the security-fix release-age exception for exactly
node-forge@1.4.1, published 2026-10-27T04:44:07.718Z. Scope: the new mobile
successors only. Reason: remove the vulnerable signature-verification library
while retaining a frozen exact graph. Its age-window exception expires in effect
at 2026-10-28T04:44:07.718Z, after the normal 1,440-minute age requirement is met.
Removal step: omit this selector in the next unpublished successor after that
window; retain immutable historical bytes and validation compatibility. Other
packages retain the normal age gate. No advisory waiver is introduced or renewed.

## December 2026 repair for PR #135

Apply CI-001 through CI-003 again to the 16 failing active versions. Publish
1.2.1 for the ten 1.2.0 families and for Fastify from 1.1.0. Move the source
default and private integration fixtures to these exact versions. Each retired
entry points directly to its active successor, including the five affected
1.1.1 releases. Preserve the historical files, records and generation checks.

- Keep the four Python manifests and update filelock to 4.3.0 and
  opentelemetry-api to 1.45.2 in the frozen locks.
- Move cross-spawn to 7.1.2 in the five non-mobile pnpm locks.
- Refresh the Expo graphs, including cross-spawn and both ws majors. Keep the
  exact SDK profile. Pin node-forge 1.4.5, zod@3.25.76 to 4.6.7 and
  decode-uri-component@0.2.2 to 0.5.1. Remove the old age exclusion from new
  releases. Preserve compatibility with the previous exact override set only
  for existing inputs.

Expo Router uses query-string 7.1.3, which calls the decoder as a CommonJS
function. The fixed decoder exports a default function. The one-line
`query-string-7.1.3.patch` reads that default. Check the package, literal
filename, patch SHA-256, patched lock snapshot and workspace together. Reject
other patch paths, bytes or packages. Carry this file through frozen installs,
dependency transactions, Metro copies and native archives. Exercise real
encoded parameters through the router's dependency in each release. Remove
the patch in a future successor when the pinned router supports the fixed
decoder without it. Keep the high and critical audit gates and the normal
1,440-minute age policy.

## Parser repair for issue #139

Apply CI-001 through CI-003 to the static and four Expo families at
1.2.2. Pin parse5 8.1.1 directly in the static development dependencies.
In Expo, scope that pin to jsdom 20.0.3 and @types/jsdom 20.0.1. Verify
that Node can load the ESM parser through Jest Expo's CommonJS dependency
chain and decode an HTML entity. Retain the decoder patch and existing
exact override profiles for previously published workspaces. Do not change
the SDK, dependency age policy, audit threshold or default Next.js selection.
Keep historical generation checks and direct retirement links. See the
[adoption procedure](../../runbooks/manage-project-quality.md#select-and-inspect).

## Expo dependency repair on PR #144

Apply CI-001 through CI-003 to the four Expo families. In 1.2.3 use the
exact [node-forge 1.7.0](https://github.com/digitalbazaar/forge/releases/tag/v1.7.0)
override and refresh [js-yaml](https://github.com/advisories/GHSA-2xrw-5p2q-h55j)
within each existing major to 3.15.3 and 4.3.3. Keep the SDK, scoped
parser overrides, decoder patch, age policy and audit threshold unchanged.
Earlier overrides remain valid for their existing workspaces. Retire the
four 1.2.2 versions from active execution and keep historical generation
and integrity checks. Preserve the full static 1.2.2 checks.
