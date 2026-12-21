#!/usr/bin/env bash
set -Eeuo pipefail

repo_root=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo_root"

status=0

if grep -RInE --include='*.yml' --include='*.yaml' \
  '^[[:space:]]*uses:[[:space:]]+[^#[:space:]]+@(main|master|v[0-9]+)([[:space:]#]|$)' \
  .github; then
  echo "GitHub Actions must be pinned to full immutable commit SHAs." >&2
  status=1
fi

if git grep -InE \
  '(AKIA[0-9A-Z]{16}|-----BEGIN ([A-Z0-9 ]+ )?PRIVATE KEY-----|gh[pousr]_[A-Za-z0-9_]{20,}|tskey-(auth|api)-[A-Za-z0-9-]{10,})' \
  -- ':!scripts/check-repository.sh'; then
  echo "A value resembling a credential was found in tracked source." >&2
  status=1
fi

if git ls-files | grep -E '(^|/)(terraform\.tfstate($|\.)|[^/]+\.tfplan$|\.env($|\.)|auth\.json$)'; then
  echo "A generated state, plan, environment, or authentication file is tracked." >&2
  status=1
fi

if grep -RInE '^[[:space:]]*ingress[[:space:]]*\{' infra/dev-host --include='*.tf'; then
  echo "Inline security-group ingress is forbidden for the development host." >&2
  status=1
fi

if ! grep -Eq '^[[:space:]]*prevent_destroy[[:space:]]*=[[:space:]]*true' infra/dev-host/storage.tf; then
  echo "The persistent project volume must retain prevent_destroy = true." >&2
  status=1
fi

if ! grep -Eq '^[[:space:]]*prevent_destroy[[:space:]]*=[[:space:]]*true' infra/dev-host/hcp_identity.tf; then
  echo "The HCP OIDC provider and deployment roles must be protected from accidental destruction." >&2
  status=1
fi

if grep -Eq '^[[:space:]]*secret_string(_wo)?[[:space:]]*=' infra/dev-host/secrets.tf; then
  echo "Federation must not provision static Tailscale enrollment secrets." >&2
  status=1
fi

hcp_self_management=$(sed -n '/[Ss]id[[:space:]]*=[[:space:]]*"ManageDevelopmentHostRole"/,/^[[:space:]]*}/p' infra/dev-host/hcp_identity.tf)
if grep -q 'hcp-apply' <<<"$hcp_self_management"; then
  echo "The dynamic apply role must not be allowed to modify its own permissions." >&2
  status=1
fi

if ! grep -Eq '^[[:space:]]*user_data_replace_on_change[[:space:]]*=[[:space:]]*true' infra/dev-host/compute.tf; then
  echo "Bootstrap changes must trigger a reviewed compute replacement." >&2
  status=1
fi

if grep -Eq '^[[:space:]]*key_name[[:space:]]*=' infra/dev-host/compute.tf; then
  echo "The development host must not use an EC2 key pair." >&2
  status=1
fi

if ! grep -Eq '^[[:space:]]*tags[[:space:]]*=[[:space:]]*local\.common_tags' infra/dev-host/providers.tf; then
  echo "The AWS provider must apply the common traceability tags." >&2
  status=1
fi

if ! ./scripts/install-host-agents.sh validate-source; then
  status=1
fi

if ! ./scripts/tests/install-host-agents.sh; then
  status=1
fi

if ! python3 ./scripts/tests/test_host_policy_bootstrap.py; then
  status=1
fi

if ! python3 ./scripts/tests/test_repository_agents.py; then
  status=1
fi

if ! python3 -B ./scripts/tests/test_nested_agents.py; then
  status=1
fi

if ! python3 -B ./scripts/tests/test_specification_skill.py; then
  status=1
fi

if ! python3 -B ./scripts/tests/test_project_bootstrap.py; then
  status=1
fi

if ! python3 -B ./scripts/tests/test_workflow_skills.py; then
  status=1
fi

if ! python3 -B ./scripts/tests/test_decision_records.py; then
  status=1
fi

if ! python3 -B ./scripts/tests/test_project_manifest.py; then
  status=1
fi

if ! python3 -B infra/dev-host/lib/host_tools.py validate infra/dev-host/host-tools.json; then
  status=1
fi

if ! python3 -B scripts/tests/test_host_tools.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_android_key_rotation.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_android_runner.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_rootless_toolchain.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_tailscale_federation.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_private_apps.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_dependencies.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_toolchains.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_native_builds.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_apk_metadata.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_mobile.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_expo_go.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_metro_security.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_metro_spike.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_metro_protocol.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_metro_contract.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_metro_state.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_metro_sessions.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_metro_retention.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_metro_routes.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_metro_proxy.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_skills.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_templates.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_repositories.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_worktrees.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_repository_credentials.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_python.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_mobile_backend.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_groups.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_database.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_database_template_source.py; then
  status=1
fi

if ! python3 -B scripts/check-template-releases.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_dashboard_inventory.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_dashboard_collector.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_dashboard_install.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_dashboard_observation.py; then
  status=1
fi
if ! python3 -B scripts/tests/test_dashboard_reads.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_dashboard_status.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_dashboard_metro.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_dashboard_go.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_dashboard_links.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_fastify.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_controls.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_dashboard_controls.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_static.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_project_smoke.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_ci_workflow_diagnostics.py; then
  status=1
fi
if ! python3 -B scripts/tests/test_project_quality.py; then
  status=1
fi

if ! python3 -B scripts/tests/test_android_start.py; then
  status=1
fi

if ! python3 -B -m unittest discover -s scripts/tests -p 'test_production_*.py'; then
  status=1
fi

if ! python3 -B -m unittest discover -s templates/production/v1/bootstrap/tests; then
  status=1
fi

if ! python3 -B -m unittest discover -s templates/production/v1/mail; then
  status=1
fi

exit "$status"
