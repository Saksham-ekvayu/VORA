#!/bin/sh
# Deploys images built by build.sh with the given tag:
#   - tags them :latest (what docker-compose.yml runs)
#   - starts Postgres, runs migrations
#   - recreates ONLY the given services; all others keep running untouched
#
# Usage: sh deploy/up.sh <tag> [service ...]
# Environment: services/<name>/.env (PORT, SERVICE_NAME) + shared/.env (everything else).
set -eu
cd "$(dirname "$0")/.."

tag=${1:?usage: up.sh <tag> [service ...]}
shift
# Populate shared/.env from CI/CD variable ENV_FILE if provided, or host deploy config
if [ -n "${ENV_FILE:-}" ]; then
    if [ -f "$ENV_FILE" ]; then
        echo "Using shared/.env from CI/CD file variable ENV_FILE"
        cp "$ENV_FILE" shared/.env
    else
        echo "Creating shared/.env from CI/CD variable ENV_FILE"
        printf '%s\n' "$ENV_FILE" > shared/.env
    fi
elif [ -f "${VORA_SECRETS_FILE:-/deploy-config/backend.env}" ]; then
    echo "Notice: ENV_FILE not passed; using host deploy config ${VORA_SECRETS_FILE:-/deploy-config/backend.env}"
    cp "${VORA_SECRETS_FILE:-/deploy-config/backend.env}" shared/.env
fi

for f in shared/.env; do
    [ -f "$f" ] || { echo "Missing backend/$f" >&2; exit 1; }
done

# Production secrets are not in git: shared/.env holds REDACTED placeholders and
# the real values live on the deploy machine in D:\vora-deploy\config\backend.env
# (mounted into CI jobs as /deploy-config/backend.env). They are copied to
# deploy/.secrets.env (git-ignored), which docker-compose.yml loads after shared/.env.
secrets_src=${VORA_SECRETS_FILE:-/deploy-config/backend.env}
: > deploy/.secrets.env
if [ -f "$secrets_src" ]; then
    grep -E '^[A-Z_]+=' "$secrets_src" > deploy/.secrets.env || true
fi

# Refuse to deploy placeholder secrets: running containers keep their current
# values instead of being recreated with e.g. JWT_SECRET=REDACTED.
is_placeholder='=(REDACTED|change-me|your-.*)?[[:space:]]*(#.*)?$'
missing=""
for key in $(grep -E "^[A-Z_]*(SECRET|SALT|PASS|KEY)[A-Z_]*$is_placeholder" shared/.env | cut -d= -f1); do
    if ! grep -E "^$key=" deploy/.secrets.env | grep -qvE "^$key$is_placeholder"; then
        missing="$missing $key"
    fi
done
if [ -n "$missing" ]; then
    echo "ERROR: no real value for:$missing" >&2
    echo "shared/.env only has placeholders and $secrets_src does not provide them." >&2
    echo "Add them to D:\\vora-deploy\\config\\backend.env on the deploy machine. Nothing was changed." >&2
    exit 1
fi
echo "Secrets: $(wc -l < deploy/.secrets.env) value(s) loaded from $secrets_src"

sh deploy/ports.sh > /dev/null
# .ports.env supplies the host ports (from each services/<name>/.env)
compose() { docker compose --env-file shared/.env --env-file deploy/.ports.env "$@"; }

docker network inspect vora-shared-network > /dev/null 2>&1 || docker network create vora-shared-network

docker tag "vora-backend-base:$tag" vora-backend-base:latest

compose up -d postgres
# Migrations on every deploy (no-op when the schema is current)
compose up --no-deps --force-recreate --exit-code-from migrate migrate

# The database must match the models in the new code. If a model changed without
# an Alembic migration, stop here: the running services keep the old code instead
# of being recreated against columns that don't exist.
if ! compose run --rm --no-deps -T migrate alembic check > deploy/.alembic-check.txt 2>&1; then
    echo "ERROR: database schema does not match the code (missing Alembic migration):" >&2
    grep -E "Detected (added|removed|type)" deploy/.alembic-check.txt | sed 's/^.*Detected/  - Detected/' >&2 || cat deploy/.alembic-check.txt >&2
    echo "Create it with:  cd backend/shared && alembic revision --autogenerate -m \"...\"" >&2
    echo "then review, commit and merge it. No service was restarted." >&2
    exit 1
fi

# Tag service :latest images only after migrations and schema checks pass so a failed
# deploy never leaves :latest pointing ahead of the running containers.
for svc in "$@"; do
    docker tag "vora-$svc:$tag" "vora-$svc:latest"
done

if [ "$#" -gt 0 ]; then
    echo "=== recreating: $*"
    compose up -d --no-deps --force-recreate "$@"
fi
# Starts any service that isn't running yet (first deploy); running ones are left alone
compose up -d --no-recreate

# Old per-commit tags only cost disk; keep :latest and the current deploy tag
for img in vora-backend-base vora-backend-test "$@"; do
    case "$img" in vora-*) repo=$img ;; *) repo="vora-$img" ;; esac
    docker images "$repo" --format '{{.Tag}}' | grep -vxE "latest|$tag" | xargs -r -I{} docker rmi "$repo:{}" > /dev/null 2>&1 || true
done
docker image prune -f > /dev/null
