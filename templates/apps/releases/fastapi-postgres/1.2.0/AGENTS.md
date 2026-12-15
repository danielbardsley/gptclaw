# Python backend guidance

Read api/AGENTS.md and api/docs/python-standards.md. Operate the API and database
through the parent project. Use existing database plan/apply and recovery controls.
Keep health, readiness, API documentation and security checks as routes evolve.
There is no web component. Never log payloads or credentials or reset user data.

## Adapting the example

Keep the product contract, tests and client in sync. Example resources, screens
and payloads are application code. Replace their journeys when changing domains.
Keep verification independent of resource names and retain coverage thresholds.
Update the synthetic seed, explicitly selected example cleanup fixture and
`checks/v1-client/scenario.cjs` with the application. Preserve the previous
released client for compatibility checks and keep applied migrations intact.
