#!/usr/bin/env bash
# Executed as root through the digest-only SSM document. No AWS keys are stored.
set -euo pipefail
umask 077

CONFIG_PATH=/etc/autoblueprint/deploy.env
STATE_DIR=/var/lib/autoblueprint
LOCK_PATH=/var/lock/autoblueprint-deploy.lock
HEALTH_ATTEMPTS=30
HEALTH_SLEEP=2
APP=autoblueprint
CANDIDATE=autoblueprint-candidate
BACKUP=autoblueprint-previous
DOCKER_CONFIG=
ROLLBACK_PENDING=0
NEW_APP_STARTED=0
CANDIDATE_STARTED=0
STATE_TMP=

is_digest() { [[ "$1" =~ ^sha256:[0-9a-f]{64}$ ]]; }
container_exists() { docker container inspect "$1" >/dev/null 2>&1; }
image_of() { docker container inspect --format '{{.Config.Image}}' "$1"; }

wait_healthy() {
    local name="$1" port="$2" attempt status
    for ((attempt=1; attempt<=HEALTH_ATTEMPTS; attempt++)); do
        status="$(docker container inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{end}}' "$name" 2>/dev/null || true)"
        if [[ "$status" == healthy ]] &&
            curl --silent --show-error --fail --max-time 3 "http://127.0.0.1:$port/healthz" |
            grep -Eq '"status"[[:space:]]*:[[:space:]]*"ok"'; then
            return 0
        fi
        sleep "$HEALTH_SLEEP"
    done
    printf 'Health check failed for %s.\n' "$name" >&2
    return 1
}

start_container() {
    local name="$1" port="$2" image="$3" restart="$4" stream="$5"
    docker run --detach --name "$name" --restart "$restart" \
        --read-only --tmpfs /tmp:rw,nosuid,noexec,size=16m \
        --cap-drop ALL --security-opt no-new-privileges \
        --memory 640m --memory-swap 640m --cpus 0.75 --pids-limit 128 \
        --user 10001:10001 --env PORT=8000 \
        --publish "127.0.0.1:$port:8000" \
        --log-driver awslogs \
        --log-opt "awslogs-region=$AWS_REGION" \
        --log-opt "awslogs-group=$LOG_GROUP" \
        --log-opt "awslogs-stream=$stream" \
        --log-opt awslogs-create-group=false \
        "$image"
}

cleanup() {
    local rc=$?
    trap - EXIT
    set +e # Cleanup must attempt every safe step even after a command fails.
    if [[ "$CANDIDATE_STARTED" == 1 ]] && container_exists "$CANDIDATE"; then
        docker rm -f "$CANDIDATE" >/dev/null
    fi
    if [[ "$rc" != 0 && "$NEW_APP_STARTED" == 1 ]] && container_exists "$APP"; then
        docker rm -f "$APP" >/dev/null
    fi
    if [[ "$rc" != 0 && "$ROLLBACK_PENDING" == 1 ]] && container_exists "$BACKUP"; then
        printf 'Replacement failed; restoring the previous container.\n' >&2
        if docker rename "$BACKUP" "$APP" &&
            docker start "$APP" >/dev/null &&
            wait_healthy "$APP" 8000; then
            printf 'Rollback restored the previous healthy deployment.\n' >&2
        else
            printf 'ROLLBACK FAILED; use SSM to inspect containers and logs before retrying.\n' >&2
        fi
    fi
    if [[ -n "$STATE_TMP" ]]; then
        rm -f -- "$STATE_TMP"
    fi
    if [[ -n "$DOCKER_CONFIG" ]]; then
        rm -rf -- "$DOCKER_CONFIG"
    fi
    exit "$rc"
}

main() {
    local digest="${1:-}" wanted previous="" existing="" registry stamp rollback_digest="" saved_previous=""
    if ! is_digest "$digest"; then
        printf 'Usage: %s sha256:<64 lowercase hexadecimal characters>\n' "$0" >&2
        return 2
    fi

    # This root-owned file is written by Terraform's cloud-init template.
    # shellcheck disable=SC1090
    source "$CONFIG_PATH"
    : "${AWS_REGION:?missing AWS region}" "${ECR_REPOSITORY:?missing ECR repository}" "${LOG_GROUP:?missing log group}"
    [[ "$ECR_REPOSITORY" =~ ^[0-9]{12}\.dkr\.ecr\.[a-z0-9-]+\.amazonaws\.com/autoblueprint-demo$ ]]
    wanted="$ECR_REPOSITORY@$digest"
    registry="${ECR_REPOSITORY%%/*}"
    stamp="$(date -u +%Y%m%dT%H%M%SZ)-$$"

    install -d -m 0750 "$STATE_DIR"
    exec 9>"$LOCK_PATH"
    if ! flock -n 9; then
        printf 'Another deployment is running.\n' >&2
        return 1
    fi
    if container_exists "$BACKUP" || container_exists "$CANDIDATE"; then
        printf 'A previous operation left a candidate/backup container; inspect it via SSM first.\n' >&2
        return 1
    fi
    if container_exists "$APP"; then
        existing="$(image_of "$APP")"
        previous="${existing#"$ECR_REPOSITORY@"}"
        if [[ "$existing" != "$ECR_REPOSITORY@$previous" ]] || ! is_digest "$previous"; then
            printf 'Existing app does not use a known digest from the expected ECR repository; refusing to replace it.\n' >&2
            return 1
        fi
        if [[ "$existing" == "$wanted" ]] && wait_healthy "$APP" 8000; then
            printf 'Requested digest is already healthy: %s\n' "$digest"
            return 0
        fi
    fi

    trap cleanup EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    # Keep registry credentials only in an ephemeral root-owned directory.
    DOCKER_CONFIG="$(mktemp -d)"
    export DOCKER_CONFIG
    aws --region "$AWS_REGION" ecr get-login-password |
        docker login --username AWS --password-stdin "$registry" >/dev/null
    docker pull "$wanted"

    # Prove the candidate is healthy before touching the running application.
    CANDIDATE_STARTED=1
    start_container "$CANDIDATE" 18000 "$wanted" no "candidate-$stamp"
    wait_healthy "$CANDIDATE" 18000
    docker rm -f "$CANDIDATE" >/dev/null
    CANDIDATE_STARTED=0

    if [[ -n "$previous" ]]; then
        docker stop --time 10 "$APP" >/dev/null
        if ! docker rename "$APP" "$BACKUP"; then
            docker start "$APP" >/dev/null || true
            return 1
        fi
        ROLLBACK_PENDING=1
    fi

    # If starting/rechecking the replacement fails, the EXIT trap restores
    # the previous container, including its original runtime configuration.
    NEW_APP_STARTED=1
    start_container "$APP" 8000 "$wanted" unless-stopped "app-$stamp"
    wait_healthy "$APP" 8000
    # Commit both digest fields in one same-directory atomic rename. Until
    # that succeeds, cleanup still rolls back the running container on error.
    if [[ -n "$previous" && "$previous" != "$digest" ]]; then
        rollback_digest="$previous"
    elif [[ -f "$STATE_DIR/deployment-state" ]]; then
        saved_previous="$(sed -n 's/^previous=//p' "$STATE_DIR/deployment-state")"
        if is_digest "$saved_previous" && [[ "$saved_previous" != "$digest" ]]; then
            rollback_digest="$saved_previous"
        fi
    fi
    STATE_TMP="$(mktemp "$STATE_DIR/.deployment-state.XXXXXX")"
    printf 'current=%s\nprevious=%s\n' "$digest" "$rollback_digest" > "$STATE_TMP"
    mv -fT -- "$STATE_TMP" "$STATE_DIR/deployment-state"
    STATE_TMP=
    NEW_APP_STARTED=0
    ROLLBACK_PENDING=0

    # Metadata and healthy app are now committed. If cleanup alone fails,
    # preserve both containers and stop; the operator inspects via SSM.
    if container_exists "$BACKUP" && ! docker rm "$BACKUP" >/dev/null; then
        printf 'Deployment committed; previous container cleanup failed. Inspect via SSM before retrying.\n' >&2
        return 1
    fi
    printf 'Healthy deployment: %s\n' "$digest"
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
