#!/usr/bin/env bash
# Test production deployment logic without Docker daemon, AWS account or credentials.
set -euo pipefail
script="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/scripts/deploy.sh"
bash -n "$script"
root="$(mktemp -d)"
trap 'rm -rf -- "$root"' EXIT
digest_a="sha256:$(printf 'a%.0s' {1..64})"
digest_b="sha256:$(printf 'b%.0s' {1..64})"
repo=123456789012.dkr.ecr.ap-south-1.amazonaws.com/autoblueprint-demo

run_test() {
    local mode="$1" expected_rc="$2" initial_ref="$3" selected="$4" want_ref="$5" work rc=0
    work="$root/$mode"
    mkdir -p "$work/containers"
    printf 'AWS_REGION=ap-south-1\nECR_REPOSITORY=%s\nLOG_GROUP=/autoblueprint/demo\n' "$repo" > "$work/config"
    if [[ -n "$initial_ref" ]]; then
        printf '%s\nhealthy\n' "$initial_ref" > "$work/containers/autoblueprint"
        mkdir -p "$work/state"
        printf 'current=%s\nprevious=\n' "${initial_ref##*@}" > "$work/state/deployment-state"
    fi
    if [[ "$mode" == metadata_directory ]]; then
        rm "$work/state/deployment-state"
        mkdir "$work/state/deployment-state"
    fi
    if [[ "$mode" == stale_candidate ]]; then
        printf '%s\nhealthy\n' "$repo@$digest_b" > "$work/containers/autoblueprint-candidate"
    fi

    # Use a fresh shell so the script's real EXIT trap and errexit behavior run.
    MOCK_WORK="$work" MOCK_MODE="$mode" DEPLOY_SCRIPT="$script" REQUEST_DIGEST="$selected" NEW_DIGEST="$digest_b" \
        bash <<'MOCK' > "$work/output" 2>&1 || rc=$?
set -euo pipefail
source "$DEPLOY_SCRIPT"
CONFIG_PATH="$MOCK_WORK/config"
STATE_DIR="$MOCK_WORK/state"
LOCK_PATH="$MOCK_WORK/lock"
HEALTH_ATTEMPTS=2
HEALTH_SLEEP=0

# Mock only the external command boundary; record calls for assertions.
aws() {
    printf 'aws %s\n' "$*" >> "$MOCK_WORK/calls"
    printf 'ephemeral-mock-token\n'
}
curl() {
    printf '{"status":"ok"}\n'
}
mv() {
    if [[ "$MOCK_MODE" == metadata_failed && "${@: -1}" == */deployment-state ]]; then return 1; fi
    command mv "$@"
}
docker() {
    local cmd="$1" name="" ref="" fmt="" status=healthy
    shift
    printf 'docker %s %s\n' "$cmd" "$*" >> "$MOCK_WORK/calls"
    case "$cmd" in
        container)
            [[ "$1" == inspect ]]
            shift
            if [[ "$1" == --format ]]; then
                fmt="$2"; name="$3"
                [[ -f "$MOCK_WORK/containers/$name" ]] || return 1
                if [[ "$fmt" == *Config.Image* ]]; then
                    head -1 "$MOCK_WORK/containers/$name"
                else
                    tail -1 "$MOCK_WORK/containers/$name"
                fi
            else
                [[ -f "$MOCK_WORK/containers/$1" ]]
            fi
            ;;
        login) cat >/dev/null ;;
        pull) [[ "$MOCK_MODE" != pull_failed ]] ;;
        run)
            local all="$*"
            [[ "$all" == *"--read-only"* && "$all" == *"--cap-drop ALL"* && "$all" == *"--security-opt no-new-privileges"* && "$all" == *"--memory 640m --memory-swap 640m --cpus 0.75 --pids-limit 128"* && "$all" == *"--user 10001:10001"* && "$all" == *"--publish 127.0.0.1:"* ]]
            ref="${@: -1}"
            while (( $# )); do
                if [[ "$1" == --name ]]; then name="$2"; break; fi
                shift
            done
            [[ -n "$name" && ! -e "$MOCK_WORK/containers/$name" ]]
            if [[ "$MOCK_MODE" == candidate_failed && "$name" == autoblueprint-candidate ]] ||
                [[ "$MOCK_MODE" == replacement_failed && "$name" == autoblueprint && "$ref" == *"@$NEW_DIGEST" ]] ||
                [[ "$MOCK_MODE" == first_deploy_failed && "$name" == autoblueprint ]]; then
                status=unhealthy
            fi
            printf '%s\n%s\n' "$ref" "$status" > "$MOCK_WORK/containers/$name"
            printf 'mock-container\n'
            ;;
        rm)
            name="${@: -1}"
            if [[ "$MOCK_MODE" == cleanup_failed && "$name" == autoblueprint-previous ]]; then return 1; fi
            rm "$MOCK_WORK/containers/$name"
            ;;
        stop)
            name="${@: -1}"
            [[ -e "$MOCK_WORK/containers/$name" ]]
            ;;
        rename)
            mv "$MOCK_WORK/containers/$1" "$MOCK_WORK/containers/$2"
            ;;
        start)
            [[ -e "$MOCK_WORK/containers/$1" ]]
            ;;
        *) printf 'Unexpected docker command: %s\n' "$cmd" >&2; return 99 ;;
    esac
}
main "$REQUEST_DIGEST"
MOCK

    if [[ "$rc" != "$expected_rc" ]]; then
        printf 'FAIL %s: expected rc=%s, actual=%s\n' "$mode" "$expected_rc" "$rc" >&2
        cat "$work/output" >&2
        return 1
    fi
    if [[ -n "$want_ref" ]]; then
        [[ -f "$work/containers/autoblueprint" ]]
        [[ "$(head -1 "$work/containers/autoblueprint")" == "$want_ref" ]]
    else
        [[ ! -e "$work/containers/autoblueprint" ]]
    fi
    if [[ "$mode" != stale_candidate ]]; then
        [[ ! -e "$work/containers/autoblueprint-candidate" ]]
    fi
    if [[ "$mode" == cleanup_failed ]]; then
        [[ -e "$work/containers/autoblueprint-previous" ]]
        grep -q "Deployment committed" "$work/output"
    else
        [[ ! -e "$work/containers/autoblueprint-previous" ]]
    fi
    if [[ "$mode" == idempotent || "$mode" == invalid_digest || "$mode" == foreign_existing || "$mode" == stale_candidate ]]; then
        if [[ -e "$work/calls" ]]; then
            if grep -Eq 'aws |docker pull|docker run' "$work/calls"; then return 1; fi
        fi
    fi
    if [[ "$mode" == replacement_failed ]]; then
        grep -q 'Rollback restored' "$work/output"
    fi
    if [[ "$mode" == update_success || "$mode" == cleanup_failed ]]; then
        [[ "$(cat "$work/state/deployment-state")" == "$(printf 'current=%s\nprevious=%s' "$digest_b" "$digest_a")" ]]
    elif [[ "$mode" == metadata_directory ]]; then
        [[ -d "$work/state/deployment-state" ]]
        [[ -z "$(ls -A "$work/state/deployment-state")" ]]
        grep -q "Rollback restored" "$work/output"
    elif [[ "$mode" == metadata_failed ]]; then
        [[ "$(cat "$work/state/deployment-state")" == "$(printf 'current=%s\nprevious=' "$digest_a")" ]]
        grep -q "Rollback restored" "$work/output"
    fi
    printf 'PASS %s\n' "$mode"
}

run_test first_deploy 0 '' "$digest_a" "$repo@$digest_a"
run_test update_success 0 "$repo@$digest_a" "$digest_b" "$repo@$digest_b"
run_test idempotent 0 "$repo@$digest_a" "$digest_a" "$repo@$digest_a"
run_test candidate_failed 1 "$repo@$digest_a" "$digest_b" "$repo@$digest_a"
run_test replacement_failed 1 "$repo@$digest_a" "$digest_b" "$repo@$digest_a"
run_test pull_failed 1 "$repo@$digest_a" "$digest_b" "$repo@$digest_a"
run_test first_deploy_failed 1 '' "$digest_b" ''
run_test invalid_digest 2 "$repo@$digest_a" invalid "$repo@$digest_a"
run_test foreign_existing 1 'different/image:latest' "$digest_b" 'different/image:latest'
run_test metadata_failed 1 "$repo@$digest_a" "$digest_b" "$repo@$digest_a"
run_test metadata_directory 1 "$repo@$digest_a" "$digest_b" "$repo@$digest_a"
run_test cleanup_failed 1 "$repo@$digest_a" "$digest_b" "$repo@$digest_b"
run_test stale_candidate 1 "$repo@$digest_a" "$digest_b" "$repo@$digest_a"
