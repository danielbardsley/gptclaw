# Web and API guidance

Read `api/AGENTS.md` and `api/docs/python-standards.md` for Python work and
`web/AGENTS.md` for frontend work. Use the group runner with the repository root;
components cannot be started independently. Dependency/format jobs require the
whole group stopped and an explicit component. The shared fixture uses synthetic data
stored in the project-owned PostgreSQL database. Use only the platform database
operations for migration/reset/restore; never log payloads or credential values.
Local development credentials are selected read-only runtime files outside Git.

## Adapting the example

Keep the product contract, tests and client in sync. Example resources, screens
and payloads are application code. Replace their journeys when changing domains.
Keep verification independent of resource names and retain coverage thresholds.
Update the synthetic seed, explicitly selected example cleanup fixture and
`checks/v1-client/scenario.cjs` with the application. Preserve the previous
released client for compatibility checks and keep applied migrations intact.
Keep the product browser journey in `checks/journey.cjs`.
