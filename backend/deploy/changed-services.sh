#!/bin/sh
# Prints the services whose RUNNING image is not built from the current commit's
# code (space-separated, may be empty). Used by the build job to decide what to
# rebuild/redeploy, and by the healthcheck to prove the server runs this commit.
#
# Each image carries the git commit it was built from (label
# org.opencontainers.image.revision, set by deploy/build.sh). For every service
# the label of vora-<service>:latest is compared with HEAD:
#   - no label / commit unknown (e.g. older than the fetched history) -> rebuild
#   - label == HEAD                                                     -> up to date
#   - otherwise rebuild if anything it depends on changed since then:
#       services/<name>/, shared/, Dockerfile, .dockerignore,
#       docker-compose.yml, pyproject.toml, any services/*/requirements.txt
# This catches changes from earlier merges whose pipelines failed and never
# deployed (comparing only with the previous push would skip them).
#
#   DEPLOY_SERVICES="a b" / "all"   explicit override (e.g. "Run pipeline" form)
set -eu
cd "$(dirname "$0")/.."

all=$(for d in services/*/; do basename "$d"; done)

if [ -n "${DEPLOY_SERVICES:-}" ]; then
    if [ "$DEPLOY_SERVICES" = "all" ]; then echo $all; else echo "$DEPLOY_SERVICES"; fi
    exit 0
fi

head=$(git rev-parse HEAD)
common='^(shared/|Dockerfile$|\.dockerignore$|docker-compose\.yml$|pyproject\.toml$|services/[^/]+/requirements\.txt$)'
label='{{ with .Config.Labels }}{{ index . "org.opencontainers.image.revision" }}{{ end }}'

out=""
for svc in $all; do
    running_img=$(docker inspect -f '{{.Image}}' "vora-$svc" 2>/dev/null || true)
    latest_img=$(docker image inspect -f '{{.Id}}' "vora-$svc:latest" 2>/dev/null || true)
    if [ -n "$latest_img" ] && [ "$running_img" != "$latest_img" ]; then
        out="$out $svc"
        continue
    fi
    rev=$(docker image inspect -f "$label" "vora-$svc:latest" 2>/dev/null || true)
    if ! echo "$rev" | grep -qE '^[0-9a-f]{40}$' || ! git cat-file -e "$rev^{commit}" 2>/dev/null; then
        out="$out $svc"
        continue
    fi
    [ "$rev" = "$head" ] && continue
    if git diff --name-only "$rev" "$head" | grep -qE "$common|^services/$svc/"; then
        out="$out $svc"
    fi
done
echo $out
