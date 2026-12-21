#!/usr/bin/env bash
# A disposable, network-isolated cluster shared only by these containers.
set -euo pipefail
cd "$(dirname "$0")"
engine=${1:-podman}
case "$engine" in
  docker|podman) ;;
  *) exit 2 ;;
esac
fixture=$(mktemp -d)
id=pilot-$(basename "$fixture" | tr '[:upper:]' '[:lower:]')
checks="localhost/receipt-tests:$id"
browser="localhost/receipt-browser:$id"
postgres=docker.io/library/postgres@sha256:9551dd5bf356409a21b31248f49b33bba9bb1877365f3a7e933aecd9af3cf52d
database=
web=
cleanup_pilot() {
  if [[ -n "$web" ]]; then "$engine" rm -f "$web" >/dev/null; fi
  if [[ -n "$database" ]]; then "$engine" rm -f "$database" >/dev/null; fi
  "$engine" image rm "$checks" >/dev/null 2>&1 || true
  "$engine" image rm "$browser" >/dev/null 2>&1 || true
  rm -f "$fixture/password"
  rmdir "$fixture"
}
trap cleanup_pilot EXIT
umask 077
python3 -c 'import secrets; print(secrets.token_urlsafe(32))' > "$fixture/password"
"$engine" build --quiet --target checks -t "$checks" .
"$engine" build --quiet -f tests/Browser.Dockerfile -t "$browser" .
"$engine" run --rm "$checks" sh -ec '
  uv export --locked --no-emit-project --all-groups --format requirements-txt -o /tmp/requirements.txt >/dev/null
  pip-audit -r /tmp/requirements.txt --disable-pip --no-deps --require-hashes'
database=$("$engine" run --rm -d --network=none --tmpfs /var/lib/postgresql:rw,size=512m \
  -v "$fixture:/fixture:ro" -e POSTGRES_DB=pilot -e POSTGRES_USER=pilot_admin -e POSTGRES_INITDB_ARGS=--auth-host=scram-sha-256 \
  -e POSTGRES_PASSWORD_FILE=/fixture/password "$postgres")
for iteration in {1..40}; do
  if "$engine" exec "$database" pg_isready -h 127.0.0.1 -U pilot_admin -d pilot >/dev/null; then break; fi
  sleep 1
done
shared=(--network="container:$database" -v "$fixture:/fixture:ro" -v "$PWD/tests:/workspace/tests:ro")
run=("${shared[@]}" -v "$PWD/src:/workspace/src:ro" "$checks")
"$engine" run --rm "${run[@]}" sh -ec '
  isort --check-only src tests
  black --check src tests
  ruff check src tests
  mypy src tests
  bandit -qr src
  coverage run -m pytest -p no:cacheprovider -q --tb=short
  coverage report
  coverage json -o /tmp/coverage.json
  python -c "import json; r=json.load(open(\"/tmp/coverage.json\"))[\"totals\"]; assert r[\"covered_lines\"] >= .8*r[\"num_statements\"] > 0 and r[\"covered_branches\"] >= .8*r[\"num_branches\"] > 0"'
web=$("$engine" run --rm -d "${run[@]}" python tests/fixture.py)
"$engine" run --rm "${shared[@]}" "$browser" node /workspace/tests/browser.cjs
