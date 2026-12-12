#!/bin/sh
# Reads PORT from every services/<name>/.env and writes deploy/.ports.env with
# one <NAME>_PORT=<port> line per service (e.g. AUTHENTICATION_SERVICE_PORT=7001).
# docker-compose.yml uses these for the host port mappings.
set -eu
cd "$(dirname "$0")/.."

out=deploy/.ports.env
: > "$out"
for dir in services/*/; do
    svc=$(basename "$dir")
    port=$(sed -n 's/^[[:space:]]*PORT[[:space:]]*=[[:space:]]*\([0-9][0-9]*\).*/\1/p' "$dir.env" 2>/dev/null | head -n 1)
    if [ -z "$port" ]; then
        echo "ERROR: no PORT=... in $dir.env" >&2
        exit 1
    fi
    var=$(echo "$svc" | tr 'a-z-' 'A-Z_')_PORT
    echo "$var=$port" >> "$out"
done
cat "$out"
