#!/bin/sh
# Start the web app server in a container (the Dockerfile's CMD).
#
# Every folder that must survive a redeploy is placed under CP_DATA_ROOT (/data: mount a
# persistent volume there) unless its own variable is already set. PORT comes from the
# platform (Railway sets it); CP_BIND_HOST is 0.0.0.0 in the image so the platform can
# reach the server. CP_ALLOWED_HOSTS must name the public host (see deploy/README.md).
set -eu

# On Railway, answer its health check and the service's public name without hand edits.
# The health check calls `/` (set "Healthcheck Path" to / in the service settings) with
# the Host header healthcheck.railway.app; a host missing from CP_ALLOWED_HOSTS gets 400
# and the deploy fails. RAILWAY_PUBLIC_DOMAIN is set by Railway once a domain exists.
if [ -n "${RAILWAY_ENVIRONMENT_NAME:-}${RAILWAY_SERVICE_ID:-}" ]; then
    hosts="${CP_ALLOWED_HOSTS:-127.0.0.1,localhost}"
    for extra in healthcheck.railway.app ${RAILWAY_PUBLIC_DOMAIN:-}; do
        case ",$hosts," in
            *",$extra,"*) ;;
            *) hosts="$hosts,$extra" ;;
        esac
    done
    export CP_ALLOWED_HOSTS="$hosts"
    # Links in queue emails point at the service's public address unless set by hand.
    if [ -z "${CP_APP_BASE_URL:-}" ] && [ -n "${RAILWAY_PUBLIC_DOMAIN:-}" ]; then
        export CP_APP_BASE_URL="https://$RAILWAY_PUBLIC_DOMAIN"
    fi
fi

: "${CP_DATA_ROOT:=/data}"
export CP_APP_DATA_ROOT="${CP_APP_DATA_ROOT:-$CP_DATA_ROOT/app_data}"
export CP_EVIDENCE_ROOT="${CP_EVIDENCE_ROOT:-$CP_DATA_ROOT/evidence}"
export CP_URL_HISTORY_ROOT="${CP_URL_HISTORY_ROOT:-$CP_DATA_ROOT/url_history}"
export CP_KNOWLEDGE_ROOT="${CP_KNOWLEDGE_ROOT:-$CP_DATA_ROOT/knowledge_store}"
export CP_MODEL_CACHE_DIR="${CP_MODEL_CACHE_DIR:-$CP_DATA_ROOT/model_cache}"
export CP_SPEND_DIR="${CP_SPEND_DIR:-$CP_DATA_ROOT/spend}"
# The app log (logs/audit.jsonl in a checkout). The record of sign-ins and downloads is
# app_data/audit/user_actions.jsonl, already under CP_APP_DATA_ROOT.
export AUDIT_LOG_PATH="${AUDIT_LOG_PATH:-$CP_DATA_ROOT/logs/audit.jsonl}"
EXPORTS="${CP_EXPORTS_DIR:-$CP_DATA_ROOT/exports}"

mkdir -p "$CP_APP_DATA_ROOT" "$CP_EVIDENCE_ROOT" "$CP_URL_HISTORY_ROOT" \
    "$CP_KNOWLEDGE_ROOT" "$CP_MODEL_CACHE_DIR" "$CP_SPEND_DIR" "$EXPORTS" \
    "$(dirname "$AUDIT_LOG_PATH")"

# A public server will not start without an admin. On a fresh volume, create the first
# one from CP_BOOTSTRAP_ADMIN_USERNAME / CP_BOOTSTRAP_ADMIN_PASSWORD (a temporary password,
# changed at the first sign-in). Does nothing once any account exists. Never on a disk
# that is not a mounted volume: an admin there would let the app start on storage that is
# wiped at the next deploy, instead of failing at once as it does without accounts.
volume_mounted() {
    if [ -n "${RAILWAY_ENVIRONMENT_NAME:-}${RAILWAY_SERVICE_ID:-}" ]; then
        mount="${RAILWAY_VOLUME_MOUNT_PATH:-}"
        mount="${mount%/}"
        [ -n "$mount" ] || return 1
        # Every folder that must survive a redeploy sits on the volume ("/data/" and
        # "/data" are the same place).
        for dir in "$CP_DATA_ROOT" "$CP_APP_DATA_ROOT" "$CP_EVIDENCE_ROOT" \
            "$CP_URL_HISTORY_ROOT" "$CP_KNOWLEDGE_ROOT" "$CP_SPEND_DIR" "$EXPORTS" \
            "$(dirname "$AUDIT_LOG_PATH")"; do
            case "${dir%/}/" in
                "$mount"/*) ;;
                *) return 1 ;;
            esac
        done
    else
        grep -qs " $CP_DATA_ROOT " /proc/mounts
    fi
}
if [ -n "${CP_BOOTSTRAP_ADMIN_USERNAME:-}" ]; then
    if [ -s "$CP_APP_DATA_ROOT/accounts/accounts.json" ]; then
        echo "start: accounts exist; CP_BOOTSTRAP_ADMIN_* are ignored and can be deleted" >&2
    elif volume_mounted; then
        python -m src.modules.content_processor.cli accounts bootstrap-admin
    else
        echo "start: no volume is mounted at $CP_DATA_ROOT; refusing to create the first" \
            "admin on a disk that is wiped at the next deploy. Attach a volume there." >&2
        exit 1
    fi
fi
# The bootstrap settings are never passed on to the server or the processes it starts.
unset CP_BOOTSTRAP_ADMIN_USERNAME CP_BOOTSTRAP_ADMIN_PASSWORD CP_BOOTSTRAP_ADMIN_NAME

exec python -m src.modules.content_processor.webapi \
    --exports "$EXPORTS" \
    --host "${CP_BIND_HOST:-0.0.0.0}" \
    --port "${PORT:-${CP_BIND_PORT:-8780}}" \
    --static webui/dist
