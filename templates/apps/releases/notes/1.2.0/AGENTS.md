# Web and API guidance

Read `api/AGENTS.md` and `api/docs/python-standards.md` for Python work and
`web/AGENTS.md` for frontend work. Use the group runner with the repository root;
components cannot be started independently. Dependency/format jobs require the
whole group stopped and an explicit component. The shared fixture uses synthetic data
held only in API memory. Never log payloads or introduce persistence/credentials.

## Adapting the example

Keep the product contract, tests and client in sync. Example resources, screens
and payloads are application code. Replace their journeys when changing domains.
Keep verification independent of resource names and retain coverage thresholds.
Keep the product browser journey in `checks/journey.cjs`.
