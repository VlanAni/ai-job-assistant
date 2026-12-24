#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")"

integ() {
    docker compose -p kiko-telegram-demo -f compose.integration.yaml "$@"
}

# Stop existing processes before accessing Telegram session.
integ --profile runners stop scheduler runner-telegram

# Build Telegram runner first.
integ --profile runners build runner-telegram

# Authorize Telegram account interactively.
integ --profile runners run \
    --rm \
    --no-deps \
    --entrypoint /opt/parser-venv/bin/python \
    --workdir /opt/parser \
    runner-telegram -m src --login

services="$(integ --profile runners config --services)"
integ --profile runners build

runner_hosts="$(integ run --rm --no-deps -T scheduler --list-runner-hosts)"
selected_runners=()
while IFS= read -r service; do
    if [[ "$service" != runner-* ]] || ! grep -Fxq -- "$service" <<< "$services"; then
        printf 'Scheduler job points to an unknown integration runner: %s\n' "$service" >&2
        exit 1
    fi
    selected_runners+=("$service")
done <<< "$runner_hosts"

running_services="$(integ --profile runners ps --status running --services)"
services_to_stop=()
while IFS= read -r service; do
    case "$service" in
        scheduler)
            services_to_stop+=("$service")
            ;;
        runner-*)
            if ! grep -Fxq -- "$service" <<< "$runner_hosts"; then
                services_to_stop+=("$service")
            fi
            ;;
    esac
done <<< "$running_services"
if [[ -n "${services_to_stop[0]:-}" ]]; then
    integ --profile runners stop "${services_to_stop[@]}"
fi

# Start jobs only after the selected runners pass their health checks.
integ up -d --wait web "${selected_runners[@]}"
integ up -d --wait --no-deps --force-recreate scheduler
