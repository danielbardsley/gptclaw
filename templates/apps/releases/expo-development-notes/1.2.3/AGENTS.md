# Native development project guidance

Read the product spec/design/tasks and preserve unrelated changes. Use the exact
SDK-57 development profile and frozen Node/pnpm tools. Run managed verify; build
exports JS/assets, while native-build submits only with explicit configured scope.
Use generated-native ownership; do not commit or overwrite hand-edited android/ios
source. Keep app configuration static and public, and all credentials outside source.
Do not install host packages, expose public Metro or submit stores/updates.

## Adapting the example

Keep the product contract, tests and client in sync. Example resources, screens
and payloads are application code. Replace their journeys when changing domains.
Keep verification independent of resource names and retain coverage thresholds.
Review the API snapshot in `contract/openapi.json`, regenerate with
`node checks/contract.cjs --write` and check the consuming client and screens.
