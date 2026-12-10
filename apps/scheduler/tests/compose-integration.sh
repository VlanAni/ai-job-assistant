#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
test_root="$repo_root/apps/scheduler/tests"
cd "$repo_root"

docker compose version
docker info --format '{{.ServerVersion}}' >/dev/null
command -v python3 >/dev/null

test_dir="$(mktemp -d "${TMPDIR:-/tmp}/kiko-scheduler.XXXXXXXX")"
suffix="$(printf '%s' "${test_dir##*.}" | tr '[:upper:]' '[:lower:]')"
project="kiko-scheduler-test-$suffix"
env_file="$test_dir/fixture.env"
touch "$env_file"

export KIKO_SCHEDULER_CONFIG="$test_root/fixtures/scheduler.yaml"
export KIKO_PARSER_BACKEND_NETWORK="$project-parser-backend"
export BACKEND_URL=http://backend:8080/api/v1
export PARSER_API_KEY=fixture-api-key

compose() {
    docker compose --project-name "$project" --env-file "$env_file" \
        -f compose.scheduler.yaml -f compose.scheduler.test.yaml "$@"
}

cleanup() {
    local status=$?
    trap - EXIT
    if (( status != 0 )); then
        compose ps --all >&2 || true
        compose logs --no-color --tail=100 >&2 || true
    fi
    if ! compose down --volumes --timeout 8; then
        status=1
    fi
    rm -f "$env_file"
    rmdir "$test_dir"
    exit "$status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

compose up --build --wait --wait-timeout 60 scheduler
backend_ip="$(python3 "$test_root/verify_compose.py" "$project" "$KIKO_PARSER_BACKEND_NETWORK")"
compose run --rm --no-deps -T isolation-probe python /fixture/check_isolation.py "$backend_ip"
printf '%s\n' 'All five scheduler jobs delivered batches and logged the expected counts.'
printf '%s\n' 'The scheduler network reaches runners and cannot connect to the backend.'
