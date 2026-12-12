#!/bin/bash
# ============================================================
# bootstrap-linux.sh — single install for Ubuntu/Debian machines:
#   Downloads + registers the compliance collection agent.
#   Does NOT install remote desktop or create any user account.
#
# Run once, as root/sudo (root is needed for the full set of checks):
#   sudo ./bootstrap-linux.sh
# ============================================================

# --- CONFIG: set before distributing ---
# SERVER_URL must be an address THIS machine can reach (not localhost).
SERVER_URL="http://localhost:7010"
API_KEY="REDACTED"
# ------------------------------------------

set -e

# Optional: sudo ./bootstrap-linux.sh --enroll-token <token>   (the token comes with your invitation)
ENROLL_TOKEN=""
while [ $# -gt 0 ]; do
    case "$1" in
        --enroll-token) ENROLL_TOKEN="$2"; shift 2 ;;
        *) shift ;;
    esac
done

INSTALL_DIR="/opt/security-agent"
mkdir -p "$INSTALL_DIR"

# --- Part 1: compliance agent ---
echo "Downloading compliance agent..."
curl -s -H "X-API-Key: $API_KEY" \
    -o "$INSTALL_DIR/collect-security-status.sh" \
    "$SERVER_URL/evidence-collector/remote-agent-script-linux"
chmod +x "$INSTALL_DIR/collect-security-status.sh"

TOKEN_ARGS=()
[ -n "$ENROLL_TOKEN" ] && TOKEN_ARGS=(--enroll-token "$ENROLL_TOKEN")

"$INSTALL_DIR/collect-security-status.sh" \
    --server-url "$SERVER_URL" --api-key "$API_KEY" "${TOKEN_ARGS[@]}" --register

echo "Done. Compliance reporting active."