#!/bin/bash
# ============================================================
# collect-security-status-linux.sh
# Linux equivalent of collect-security-status.ps1 - collects the
# SAME fields (patch, antivirus, firewall, users, software) and
# POSTs to the same /evidence-collector/remote-status endpoint.
#
# One-time setup on the target machine:
#   sudo ./collect-security-status-linux.sh --server-url "http://SERVER:7010" --api-key "<key>" --register
#
# That registers a cron job that re-runs this script every 24h.
# Requires: curl, jq (installed automatically if missing)
# ============================================================

SERVER_URL=""
API_KEY=""
ENROLL_TOKEN=""   # from the invitation: tells the server which organisation this machine belongs to
REGISTER=false
INTERVAL_HOURS=24

while [[ $# -gt 0 ]]; do
    case $1 in
        --server-url) SERVER_URL="$2"; shift 2 ;;
        --api-key) API_KEY="$2"; shift 2 ;;
        --enroll-token) ENROLL_TOKEN="$2"; shift 2 ;;
        --register) REGISTER=true; shift ;;
        --interval-hours) INTERVAL_HOURS="$2"; shift 2 ;;
        *) shift ;;
    esac
done

# cron runs with PATH=/usr/bin:/bin, which hides sshd, ufw, sysctl, aa-status, modprobe...
# A missing tool would then read as "not installed" and make its checks pass falsely.
export PATH="$PATH:/usr/local/sbin:/usr/sbin:/sbin"

if [ -z "$SERVER_URL" ] || [ -z "$API_KEY" ]; then
    echo "Usage: $0 --server-url <url> --api-key <key> [--enroll-token <token>] [--register]"
    exit 1
fi

# Ensure dependencies
command -v jq >/dev/null 2>&1 || apt-get install -y jq >/dev/null 2>&1
command -v curl >/dev/null 2>&1 || apt-get install -y curl >/dev/null 2>&1

HOSTNAME=$(hostname)
COLLECTED_AT=$(date -u +"%Y-%m-%dT%H:%M:%S.000000Z")

# --- Patch status ---
PENDING_COUNT=$(apt list --upgradable 2>/dev/null | grep -c "upgradable")
LAST_UPDATE=$(stat -c %y /var/log/apt/history.log 2>/dev/null | cut -d' ' -f1)
PATCH_JSON=$(jq -n \
    --arg last "$LAST_UPDATE" \
    --argjson pending "${PENDING_COUNT:-0}" \
    '{last_hotfix_id: null, last_installed_on: $last, pending_update_count: $pending}')

# --- Antivirus status (ClamAV if present, otherwise reports not installed) ---
if command -v clamscan >/dev/null 2>&1; then
    CLAM_VERSION=$(clamscan --version 2>/dev/null | head -1)
    AV_ENABLED=$(systemctl is-active clamav-daemon 2>/dev/null | grep -q "active" && echo true || echo false)
    ANTIVIRUS_JSON=$(jq -n --arg name "ClamAV ($CLAM_VERSION)" --argjson enabled "$AV_ENABLED" \
        '{product_name: $name, enabled: $enabled, real_time_protection: $enabled, signature_last_updated: null}')
else
    ANTIVIRUS_JSON='{"product_name": null, "enabled": false, "real_time_protection": false, "signature_last_updated": null}'
fi

# --- Firewall status (ufw) ---
if command -v ufw >/dev/null 2>&1; then
    UFW_STATUS=$(ufw status | grep -q "Status: active" && echo true || echo false)
    FIREWALL_JSON=$(jq -n --argjson enabled "$UFW_STATUS" '[{name: "ufw", enabled: $enabled}]')
else
    FIREWALL_JSON='[{"name": "ufw", "enabled": false}]'
fi

# --- Users ---
USERS_JSON=$(awk -F: '$3 >= 1000 && $3 != 65534 {print $1}' /etc/passwd | while read -r u; do
    LASTLOG=$(lastlog -u "$u" 2>/dev/null | tail -1 | awk '{print $4,$5,$6,$7,$8}')
    jq -n --arg name "$u" --arg last "$LASTLOG" '{name: $name, enabled: true, last_logon: $last}'
done | jq -s '.')
CURRENT_USER=$(whoami)
TOTAL_USERS=$(echo "$USERS_JSON" | jq 'length')

USERS_FULL_JSON=$(jq -n \
    --argjson total "$TOTAL_USERS" \
    --arg current "$CURRENT_USER" \
    --argjson users "$USERS_JSON" \
    '{total_users: $total, currently_logged_in: $current, most_active_user: null, users: $users}')

# --- Software inventory (dpkg) ---
SOFTWARE_JSON=$(dpkg-query -W -f='${Package}\t${Version}\t${Maintainer}\n' 2>/dev/null | \
    jq -R 'split("\t") | {name: .[0], version: .[1], publisher: .[2], install_date: null, install_location: null}' | jq -s '.')
TOTAL_SOFTWARE=$(echo "$SOFTWARE_JSON" | jq 'length')
SOFTWARE_FULL_JSON=$(jq -n --argjson total "$TOTAL_SOFTWARE" --argjson software "$SOFTWARE_JSON" \
    '{total_software: $total, software: $software}')

# ============================================================
# ISO/IEC 27001:2022 Annex A.8 - Phase 1 evidence
# Best-effort: anything that can't be read (not root, tool missing)
# is reported as null, never guessed.
# ============================================================

# yes/no of a command's exit status as a JSON boolean
jbool() { if "$@" >/dev/null 2>&1; then echo true; else echo false; fi; }
# non-empty string -> JSON string, empty -> null
jstr() { if [ -n "$1" ]; then jq -n --arg v "$1" '$v'; else echo null; fi; }
dmi() { cat "/sys/class/dmi/id/$1" 2>/dev/null | tr -d '\n'; }

# --- device ---
[ -r /etc/os-release ] && . /etc/os-release
ARCH=$(uname -m)
case "$ARCH" in x86_64) ARCH=x64 ;; aarch64) ARCH=arm64 ;; esac
LAST_BOOT=$(uptime -s 2>/dev/null | xargs -I{} date -u -d "{}" +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null)
RECENT_LOGINS=$(last -n 5 -w --time-format iso 2>/dev/null | awk '$1!="reboot" && $1!="wtmp" && $1!="" && NF>=4 {print $1"\t"$4}' | \
    while IFS=$'\t' read -r u t; do
        TS=$(date -u -d "$t" +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null) || continue
        jq -n --arg user "$u" --arg time "$TS" '{user: $user, time_utc: $time}'
    done | jq -s '.')
[ -z "$RECENT_LOGINS" ] && RECENT_LOGINS='[]'

DEVICE_JSON=$(jq -n \
    --argjson device_id "$(jstr "$(cat /etc/machine-id 2>/dev/null)")" \
    --arg hostname "$HOSTNAME" \
    --argjson serial "$(jstr "$(dmi product_serial)")" \
    --argjson manufacturer "$(jstr "$(dmi sys_vendor)")" \
    --argjson model "$(jstr "$(dmi product_name)")" \
    --argjson os_name "$(jstr "$PRETTY_NAME")" \
    --argjson os_version "$(jstr "$VERSION_ID")" \
    --argjson os_build "$(jstr "$(uname -r)")" \
    --arg arch "$ARCH" \
    --argjson last_boot "$(jstr "$LAST_BOOT")" \
    --arg checkin "$COLLECTED_AT" \
    --argjson logins "$RECENT_LOGINS" \
    '{device_id: $device_id, hostname: $hostname, serial_number: $serial, manufacturer: $manufacturer, model: $model,
      os: {family: "linux", name: $os_name, version: $os_version, build: $os_build, architecture: $arch},
      assigned_user: null, mdm_enrolled: null, last_boot_utc: $last_boot, last_checkin_utc: $checkin,
      last_logged_in_users: $logins}')

# --- A.8.1 endpoint ---
# Disk encryption: a mount is encrypted if a dm-crypt (LUKS) device sits anywhere under it
VOLUMES_JSON=$(for m in / /home; do
    findmnt -n "$m" >/dev/null 2>&1 || continue
    SRC=$(findmnt -no SOURCE "$m" 2>/dev/null)
    ENC=$(lsblk -s -rno TYPE "$SRC" 2>/dev/null | grep -q crypt && echo true || echo false)
    jq -n --arg mount "$m" --argjson enc "$ENC" \
        '{mount: $mount, encrypted: $enc, protection_status: (if $enc then "On" else "Off" end)}'
done | jq -s '.')
[ -z "$VOLUMES_JSON" ] && VOLUMES_JSON='[]'
DISK_ENC_JSON=$(jq -n --argjson vols "$VOLUMES_JSON" \
    '{enabled: ($vols | map(select(.mount == "/")) | if length > 0 then .[0].encrypted else null end), method: "LUKS", volumes: $vols}')

AUTO_UPDATE=$(jbool grep -rqE 'APT::Periodic::Unattended-Upgrade\s+"1"' /etc/apt/apt.conf.d/)

PENDING_JSON=$(apt list --upgradable 2>/dev/null | grep upgradable | head -50 | \
    jq -R 'select(contains("upgradable from: ")) | {id: (split("/")[0]), title: ("upgradable from " + (split("upgradable from: ")[1] | rtrimstr("]"))), severity: null}' 2>/dev/null | jq -s '.')
[ -z "$PENDING_JSON" ] && PENDING_JSON='[]'

LAST_PATCH_DATE=$(echo "$LAST_UPDATE" | grep -E '^[0-9]{4}-[0-9]{2}-[0-9]{2}$')

ADMINS_JSON=$( { echo root; getent group sudo | cut -d: -f4 | tr ',' '\n'; getent group wheel | cut -d: -f4 | tr ',' '\n'; } | \
    awk 'NF' | sort -u | jq -R . | jq -s '.')

# USB mass storage blocked if the kernel module is blacklisted / disabled
if modprobe -n -v usb-storage 2>/dev/null | grep -qE 'install (/bin/true|/bin/false)' || \
   grep -rqE '^(blacklist|install) usb[-_]storage' /etc/modprobe.d/ 2>/dev/null; then
    USB_BLOCKED=true
else
    USB_BLOCKED=false
fi
REMOVABLE_JSON=$(lsblk -dno NAME,MODEL,SIZE,TRAN 2>/dev/null | awk '$NF=="usb"' | \
    while read -r name rest; do
        jq -n --arg model "$name $rest" '{model: $model, size_gb: null}'
    done | jq -s '.')
[ -z "$REMOVABLE_JSON" ] && REMOVABLE_JSON='[]'

# ufw has no per-network profiles; report its single state for all three
UFW_ON=$(jq -r '.[0].enabled' <<<"$FIREWALL_JSON")

# Screen lock from the system dconf policy (GNOME). Per-user gsettings can't be read
# from a root cron job, so without a system policy this stays null (unknown).
IDLE_DELAY=$(grep -rhE '^\s*idle-delay\s*=' /etc/dconf/db 2>/dev/null | tail -1 | grep -oE '[0-9]+' | tail -1)
LOCK_DELAY=$(grep -rhE '^\s*lock-delay\s*=' /etc/dconf/db 2>/dev/null | tail -1 | grep -oE '[0-9]+' | tail -1)
LOCK_ENABLED_VAL=$(grep -rhE '^\s*lock-enabled\s*=' /etc/dconf/db 2>/dev/null | tail -1 | sed -E 's/.*=\s*//')
if [ -n "$IDLE_DELAY" ]; then
    if [ "$IDLE_DELAY" -gt 0 ] && [ "$LOCK_ENABLED_VAL" != "false" ]; then
        SCREEN_JSON=$(jq -n --argjson t "$(( (IDLE_DELAY + ${LOCK_DELAY:-0} + 59) / 60 ))" '{enabled: true, timeout_minutes: $t}')
    else
        SCREEN_JSON='{"enabled": false, "timeout_minutes": null}'
    fi
else
    SCREEN_JSON='{"enabled": null, "timeout_minutes": null}'
fi

ENDPOINT_JSON=$(jq -n \
    --argjson screen "$SCREEN_JSON" \
    --argjson disk "$DISK_ENC_JSON" \
    --argjson auto "$AUTO_UPDATE" \
    --argjson patchdate "$(jstr "$LAST_PATCH_DATE")" \
    --argjson pending "$PENDING_JSON" \
    --argjson ufw "$UFW_ON" \
    --argjson admins "$ADMINS_JSON" \
    --argjson usb "$USB_BLOCKED" \
    --argjson removable "$REMOVABLE_JSON" \
    '{disk_encryption: $disk, os_auto_update_enabled: $auto, last_patch_date: $patchdate, pending_updates: $pending,
      firewall: {domain: $ufw, private: $ufw, public: $ufw},
      screen_lock: $screen,
      local_admins: $admins,
      usb_storage: {blocked: $usb, connected_removable_devices: $removable},
      remote_wipe_supported: null}')

# --- A.8.9 configuration ---
# service is "ssh" on Debian/Ubuntu, "sshd" elsewhere
if systemctl is-active --quiet ssh 2>/dev/null || systemctl is-active --quiet sshd 2>/dev/null; then SSH_ON=true; else SSH_ON=false; fi
RDP_ON=$(jbool systemctl is-active --quiet xrdp)

PORTS_JSON=$(ss -H -tlnp 2>/dev/null | awk '{print $4"\t"$NF}' | \
    while IFS=$'\t' read -r addr proc; do
        PORT=${addr##*:}
        NAME=$(echo "$proc" | sed -n 's/.*users:(("\([^"]*\)".*/\1/p')
        [[ "$PORT" =~ ^[0-9]+$ ]] || continue
        jq -n --argjson port "$PORT" --argjson proc "$(jstr "$NAME")" '{port: $port, protocol: "tcp", process: $proc}'
    done | jq -s 'unique_by([.port, .process]) | sort_by(.port)')
[ -z "$PORTS_JSON" ] && PORTS_JSON='[]'

CONFIG_JSON=$(jq -n --argjson ssh "$SSH_ON" --argjson rdp "$RDP_ON" --argjson ports "$PORTS_JSON" \
    '{guest_account_disabled: null, rdp_enabled: $rdp, ssh_enabled: $ssh, listening_ports: $ports}')

# --- A.8.17 clock sync ---
NTP_SERVER=""; OFFSET=""
if command -v chronyc >/dev/null 2>&1; then
    NTP_SERVER=$(chronyc sources 2>/dev/null | awk '/^\^\*/ {print $2}')
    OFFSET=$(chronyc tracking 2>/dev/null | awk '/System time/ {print $4}')
elif command -v timedatectl >/dev/null 2>&1; then
    NTP_SERVER=$(timedatectl show-timesync --property=ServerName --value 2>/dev/null)
fi
TZ_OFFSET=$(date +%z | sed -E 's/^([+-])([0-9]{2})([0-9]{2})$/UTC\1\2:\3/')
CLOCK_JSON=$(jq -n \
    --argjson ntp "$(jstr "$NTP_SERVER")" \
    --arg tz "$TZ_OFFSET" \
    --argjson offset "${OFFSET:-null}" \
    '{ntp_server: $ntp, time_zone: $tz, offset_seconds: $offset,
      within_tolerance: (if $offset == null then null else ($offset <= 1) end)}')

# ============================================================
# Phase 2/3: A.8.5, A.8.7, A.8.8, A.8.9 baseline + TLS, A.8.18, A.8.20, A.8.23, logs
# ============================================================
IS_ROOT=false; [ "$(id -u)" -eq 0 ] && IS_ROOT=true
NOW_UTC=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
# number -> JSON number, anything else -> null
jnum() { if [[ "$1" =~ ^-?[0-9]+(\.[0-9]+)?$ ]]; then echo "$1"; else echo null; fi; }
# true/false -> same, anything else (incl. empty) -> null
jtri() { case "$1" in true) echo true ;; false) echo false ;; *) echo null ;; esac; }
unit_active() { systemctl is-active --quiet "$1" 2>/dev/null; }

# --- A.8.5 authentication ---
PWQ_FILES="/etc/security/pwquality.conf $(ls /etc/security/pwquality.conf.d/*.conf 2>/dev/null)"
pwq() { grep -hE "^\s*$1\s*=" $PWQ_FILES 2>/dev/null | tail -1 | sed -E 's/^[^=]*=\s*//; s/\s+$//'; }
PWQ_PRESENT=false; grep -qs pam_pwquality /etc/pam.d/common-password && PWQ_PRESENT=true

MIN_LEN=$(pwq minlen)
[ -z "$MIN_LEN" ] && MIN_LEN=$(grep -hoE 'minlen=[0-9]+' /etc/pam.d/common-password 2>/dev/null | head -1 | cut -d= -f2)
[ -z "$MIN_LEN" ] && [ "$PWQ_PRESENT" = true ] && MIN_LEN=8        # pam_pwquality's built-in default

COMPLEX=null
if [ "$PWQ_PRESENT" = true ]; then
    COMPLEX=false
    [ "$(pwq minclass)" -ge 3 ] 2>/dev/null && COMPLEX=true
    for credit in dcredit ucredit lcredit ocredit; do
        [ "$(pwq $credit)" -lt 0 ] 2>/dev/null && COMPLEX=true
    done
fi

# 0 = no lockout configured (a real, reportable state - not "unknown")
LOCKOUT=$(grep -hE '^\s*deny\s*=' /etc/security/faillock.conf 2>/dev/null | tail -1 | sed -E 's/^[^=]*=\s*//')
[ -z "$LOCKOUT" ] && LOCKOUT=$(grep -hoE 'deny=[0-9]+' /etc/pam.d/common-auth /etc/pam.d/system-auth 2>/dev/null | head -1 | cut -d= -f2)
[ -z "$LOCKOUT" ] && LOCKOUT=0

TMOUT_SECS=$(grep -rhoE '^\s*(readonly\s+|export\s+)*TMOUT=[0-9]+' /etc/profile /etc/profile.d /etc/bash.bashrc 2>/dev/null | head -1 | grep -oE '[0-9]+$')
IDLE_MINUTES=null; [ -n "$TMOUT_SECS" ] && [ "$TMOUT_SECS" -gt 0 ] && IDLE_MINUTES=$(( (TMOUT_SECS + 59) / 60 ))

# A second factor is "enrolled" if PAM is configured to require one (TOTP / FIDO / Duo)
MFA=false
grep -qsE 'pam_(google_authenticator|u2f|oath|duo|yubico)' /etc/pam.d/sshd /etc/pam.d/common-auth /etc/pam.d/login /etc/pam.d/gdm-password && MFA=true

AUTH_JSON=$(jq -n --argjson len "$(jnum "$MIN_LEN")" --argjson lock "$(jnum "$LOCKOUT")" --argjson cplx "$COMPLEX" \
    --argjson idle "$IDLE_MINUTES" --argjson mfa "$MFA" \
    '{password_policy: {min_length: $len, lockout_threshold: $lock, complexity_required: $cplx}, idle_lock_minutes: $idle, mfa_enrolled: $mfa}')

# --- A.8.7 malware ---
EDR_PRODUCT=""; EDR_VERSION=""; RT=false; TAMPER=false; SIG_UTC=""; DETECTIONS=null
if command -v mdatp >/dev/null 2>&1; then
    EDR_PRODUCT="Microsoft Defender for Endpoint"
    EDR_VERSION=$(mdatp health --field app_version 2>/dev/null | tr -d '"\n')
    RT=$(jtri "$(mdatp health --field real_time_protection_enabled 2>/dev/null | tr -d '"\n ')")
    TAMPER=$(jtri "$(mdatp health --field tamper_protection 2>/dev/null | tr -d '"\n ' | sed 's/^enabled$/true/; s/^disabled$/false/')")
    MINS=$(mdatp health --field definitions_updated_minutes_ago 2>/dev/null | tr -d '"\n ')
    [ -n "$(jnum "$MINS" | grep -v null)" ] && SIG_UTC=$(date -u -d "$MINS minutes ago" +"%Y-%m-%dT%H:%M:%SZ")
    DETECTIONS=null     # `mdatp threat list` has no stable machine-readable output
elif unit_active falcon-sensor; then
    EDR_PRODUCT="CrowdStrike Falcon"
    EDR_VERSION=$(/opt/CrowdStrike/falconctl -g --version 2>/dev/null | sed -E 's/.*= *//')
    RT=true; TAMPER=null
elif unit_active sentinelone; then
    EDR_PRODUCT="SentinelOne"; RT=true; TAMPER=null
elif command -v clamscan >/dev/null 2>&1; then
    CLAM=$(clamscan --version 2>/dev/null | head -1)
    EDR_PRODUCT="ClamAV"; EDR_VERSION=$(echo "$CLAM" | cut -d/ -f1 | sed 's/^ClamAV //')
    SIG_RAW=$(echo "$CLAM" | cut -d/ -f3)
    [ -n "$SIG_RAW" ] && SIG_UTC=$(date -u -d "$SIG_RAW" +"%Y-%m-%dT%H:%M:%SZ" 2>/dev/null)
    # clamd alone is on-demand; real-time means the on-access scanner is running
    if unit_active clamav-clamonacc || pgrep -x clamonacc >/dev/null 2>&1; then RT=true; else RT=false; fi
    TAMPER=null
    CLAM_LOG=/var/log/clamav/clamav.log
    if [ -r "$CLAM_LOG" ]; then
        CUTOFF=$(date -d '30 days ago' +%s)
        DETECTIONS=$(awk -F' -> ' '/FOUND$/ {print $1"\t"$2}' "$CLAM_LOG" | \
            while IFS=$'\t' read -r ts rest; do
                EPOCH=$(date -d "$ts" +%s 2>/dev/null) || continue
                [ "$EPOCH" -ge "$CUTOFF" ] || continue
                THREAT=$(echo "$rest" | sed -E 's/^.*: //; s/ FOUND$//')
                # clamd only logs; it never quarantines on its own, so the outcome is unknown
                jq -n --arg t "$THREAT" --arg when "$(date -u -d "@$EPOCH" +"%Y-%m-%dT%H:%M:%SZ")" \
                    '{threat: $t, action: "unknown", time_utc: $when}'
            done | jq -s '.')
        [ -z "$DETECTIONS" ] && DETECTIONS='[]'
    fi
fi
MALWARE_JSON=$(jq -n --argjson product "$(jstr "$EDR_PRODUCT")" --argjson ver "$(jstr "$EDR_VERSION")" \
    --argjson rt "$RT" --argjson tamper "$TAMPER" --argjson sig "$(jstr "$SIG_UTC")" --argjson det "$DETECTIONS" \
    '{edr_product: $product, edr_version: $ver, realtime_protection: $rt, tamper_protection: $tamper,
      signatures_last_updated_utc: $sig, last_full_scan_utc: null, detections_last_30d: $det}')

# --- A.8.8 vulnerabilities ---
# Scanner preference: trivy (real CVEs + CVSS). Fallback: pending security-pocket updates
# from apt - no CVE ids, and the agent can't know each package's real severity, so they
# are all reported as "High" (30-day SLA on the server). Neither scanner -> scan_time null.
STATE_DIR=/var/lib/vora-agent
mkdir -p "$STATE_DIR" 2>/dev/null || STATE_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/vora-agent"
mkdir -p "$STATE_DIR" 2>/dev/null
SEEN_FILE="$STATE_DIR/vuln-first-seen.json"
[ -f "$SEEN_FILE" ] || echo '{}' > "$SEEN_FILE" 2>/dev/null

VULN_SCAN_TIME=null; VULN_FINDINGS='[]'; RAW_FINDINGS=""
if command -v trivy >/dev/null 2>&1; then
    RAW_FINDINGS=$(trivy rootfs --quiet --scanners vuln --format json --timeout 10m \
        --skip-dirs /proc --skip-dirs /sys --skip-dirs /dev --skip-dirs /run / 2>/dev/null | \
        jq -c '[.Results[]? | .Vulnerabilities[]? | {
            cve: .VulnerabilityID, package: .PkgName, installed_version: .InstalledVersion,
            fixed_version: (.FixedVersion // null),
            cvss: ([.CVSS[]? | .V3Score? // empty] | if length > 0 then max else null end),
            severity: ((.Severity // "UNKNOWN") | ascii_downcase | (.[0:1] | ascii_upcase) + .[1:]),
            internet_facing: null }]' 2>/dev/null)
    [ -n "$RAW_FINDINGS" ] && VULN_SCAN_TIME="\"$NOW_UTC\""
elif command -v apt-get >/dev/null 2>&1; then
    RAW_FINDINGS=$(apt-get -s -o Debug::NoLocking=true upgrade 2>/dev/null | grep -E '^Inst .*[-]security' | \
        sed -E 's/^Inst ([^ ]+) \[([^]]+)\] \(([^ ]+) .*/\1\t\2\t\3/' | \
        jq -R -s -c '[split("\n")[] | select(length > 0) | split("\t") |
            {cve: null, package: .[0], installed_version: .[1], fixed_version: .[2], cvss: null,
             severity: "High", internet_facing: null}]' 2>/dev/null)
    [ -n "$RAW_FINDINGS" ] && VULN_SCAN_TIME="\"$NOW_UTC\""
fi

if [ -n "$RAW_FINDINGS" ]; then
    # First time each finding was seen (kept across runs), so the SLA clock can't be reset by re-scanning
    SEEN=$(cat "$SEEN_FILE" 2>/dev/null); [ -z "$SEEN" ] && SEEN='{}'
    VULN_FINDINGS=$(jq -c --argjson seen "$SEEN" --arg now "$NOW_UTC" '
        def rank: {"Critical":0,"High":1,"Medium":2,"Low":3}[.] // 4;
        map(. + {detected_utc: ($seen[((.cve // "nocve") + "|" + .package)] // $now)})
        | sort_by([(.severity | rank), -(.cvss // 0)]) | .[0:300]' <<<"$RAW_FINDINGS" 2>/dev/null)
    [ -z "$VULN_FINDINGS" ] && VULN_FINDINGS='[]'
    # keep only still-open findings in the state file
    jq -c 'map({key: ((.cve // "nocve") + "|" + .package), value: .detected_utc}) | from_entries' \
        <<<"$VULN_FINDINGS" > "$SEEN_FILE.tmp" 2>/dev/null && mv "$SEEN_FILE.tmp" "$SEEN_FILE" 2>/dev/null
fi
if [ "$VULN_SCAN_TIME" = null ]; then VULN_FINDINGS=null; fi
VULN_JSON=$(jq -n --argjson t "$VULN_SCAN_TIME" --argjson f "$VULN_FINDINGS" '{scan_time_utc: $t, findings: $f}')

# --- A.8.9 baseline checks, TLS ---
CHECK_LINES=""
add_check() {   # id, name, expected, actual, result(true|false|anything-else=unknown)
    CHECK_LINES+="$(jq -n -c --arg id "$1" --arg name "$2" --arg exp "$3" --argjson act "$(jstr "$4")" --arg r "$5" \
        '{check_id: $id, name: $name, expected: $exp, actual: $act,
          status: (if $r == "true" then "pass" elif $r == "false" then "fail" else "unknown" end)}')"$'\n'
}
# numeric comparison -> true/false, or "unknown" when the value isn't a number
num_in() { local v="$1" lo="$2" hi="$3"; if [[ "$v" =~ ^[0-9]+$ ]]; then [ "$v" -ge "$lo" ] && [ "$v" -le "$hi" ] && echo true || echo false; else echo unknown; fi; }
SSHD_INSTALLED=false; command -v sshd >/dev/null 2>&1 && SSHD_INSTALLED=true
sshd_opt() { sshd -T 2>/dev/null | awk -v k="$1" '$1==k {print $2; exit}'; }

add_check VORA-LNX-001 "Minimum password length >= 14" ">=14" "$MIN_LEN" "$(num_in "$MIN_LEN" 14 999)"
add_check VORA-LNX-002 "Password complexity enforced" "true" "$COMPLEX" "$COMPLEX"
add_check VORA-LNX-003 "Account lockout threshold 1-10" "1..10" "$LOCKOUT" "$(num_in "$LOCKOUT" 1 10)"
MAX_DAYS=$(grep -E '^\s*PASS_MAX_DAYS' /etc/login.defs 2>/dev/null | awk '{print $2}')
add_check VORA-LNX-004 "Maximum password age 1-365 days" "1..365" "$MAX_DAYS" "$(num_in "$MAX_DAYS" 1 365)"

if [ "$SSHD_INSTALLED" = true ]; then
    V=$(sshd_opt permitrootlogin);       add_check VORA-LNX-005 "SSH root login disabled" "no" "$V" "$([ -n "$V" ] && { [ "$V" = no ] && echo true || echo false; })"
    V=$(sshd_opt permitemptypasswords);  add_check VORA-LNX-006 "SSH empty passwords disabled" "no" "$V" "$([ -n "$V" ] && { [ "$V" = no ] && echo true || echo false; })"
    V=$(sshd_opt maxauthtries);          add_check VORA-LNX-007 "SSH MaxAuthTries <= 4" "<=4" "$V" "$(num_in "$V" 1 4)"
    V=$(sshd_opt x11forwarding);         add_check VORA-LNX-008 "SSH X11 forwarding disabled" "no" "$V" "$([ -n "$V" ] && { [ "$V" = no ] && echo true || echo false; })"
else
    for n in "005 SSH root login disabled" "006 SSH empty passwords disabled" "007 SSH MaxAuthTries <= 4" "008 SSH X11 forwarding disabled"; do
        add_check "VORA-LNX-${n%% *}" "${n#* }" "n/a" "sshd not installed" true
    done
fi

add_check VORA-LNX-009 "Host firewall (ufw) active" "active" "$([ "$UFW_ON" = true ] && echo active || echo inactive)" "$UFW_ON"
add_check VORA-LNX-010 "Unattended security upgrades enabled" "true" "$AUTO_UPDATE" "$AUTO_UPDATE"

MAC_STATE=""; MAC_OK=false
if aa-status --enabled >/dev/null 2>&1; then MAC_STATE="AppArmor enabled"; MAC_OK=true
elif command -v getenforce >/dev/null 2>&1 && [ "$(getenforce 2>/dev/null)" = Enforcing ]; then MAC_STATE="SELinux enforcing"; MAC_OK=true
else MAC_STATE="no mandatory access control active"; fi
add_check VORA-LNX-011 "Mandatory access control (AppArmor/SELinux) active" "enabled" "$MAC_STATE" "$MAC_OK"

V=$(sysctl -n kernel.randomize_va_space 2>/dev/null);  add_check VORA-LNX-012 "ASLR fully enabled (randomize_va_space=2)" "2" "$V" "$([ -n "$V" ] && { [ "$V" = 2 ] && echo true || echo false; })"
V=$(sysctl -n net.ipv4.ip_forward 2>/dev/null);        add_check VORA-LNX-013 "IPv4 forwarding disabled" "0" "$V" "$([ -n "$V" ] && { [ "$V" = 0 ] && echo true || echo false; })"
V=$(sysctl -n fs.suid_dumpable 2>/dev/null);           add_check VORA-LNX-014 "Core dumps of SUID programs restricted" "0" "$V" "$([ -n "$V" ] && { [ "$V" = 0 ] && echo true || echo false; })"

if [ -r /etc/shadow ]; then
    N=$(awk -F: '($2 == "") {c++} END {print c+0}' /etc/shadow)
    add_check VORA-LNX-015 "No accounts with an empty password" "0" "$N" "$([ "$N" = 0 ] && echo true || echo false)"
else
    add_check VORA-LNX-015 "No accounts with an empty password" "0" "" unknown
fi
N=$(awk -F: '($3 == 0 && $1 != "root") {c++} END {print c+0}' /etc/passwd)
add_check VORA-LNX-016 "Only root has UID 0" "0" "$N" "$([ "$N" = 0 ] && echo true || echo false)"

SYNC=$(timedatectl show -p NTPSynchronized --value 2>/dev/null)
add_check VORA-LNX-017 "System clock synchronized (NTP)" "yes" "$SYNC" "$([ -n "$SYNC" ] && { [ "$SYNC" = yes ] && echo true || echo false; })"
AUDITD=false; unit_active auditd && AUDITD=true
add_check VORA-LNX-018 "auditd running" "active" "$([ "$AUDITD" = true ] && echo active || echo inactive)" "$AUDITD"

if [ "$IS_ROOT" = true ]; then
    N=$(cat /etc/sudoers /etc/sudoers.d/* 2>/dev/null | grep -vE '^\s*#' | grep -c NOPASSWD)
    add_check VORA-LNX-019 "No passwordless sudo (NOPASSWD)" "0 entries" "$N" "$([ "$N" = 0 ] && echo true || echo false)"
else
    add_check VORA-LNX-019 "No passwordless sudo (NOPASSWD)" "0 entries" "" unknown
fi
N=$(dpkg-query -W -f='${Package}\n' telnetd rsh-server xinetd 2>/dev/null | wc -l)
add_check VORA-LNX-020 "Telnet / rsh / xinetd servers not installed" "0" "$N" "$([ "$N" = 0 ] && echo true || echo false)"
if command -v mokutil >/dev/null 2>&1; then
    SB=$(mokutil --sb-state 2>/dev/null | head -1)
    add_check VORA-LNX-021 "Secure Boot enabled" "enabled" "$SB" "$(echo "$SB" | grep -qi 'SecureBoot enabled' && echo true || echo false)"
else
    add_check VORA-LNX-021 "Secure Boot enabled" "enabled" "" unknown
fi

CHECKS_JSON=$(echo "$CHECK_LINES" | jq -s '.')
[ -z "$CHECKS_JSON" ] && CHECKS_JSON='[]'

# TLS versions this machine's OpenSSL will actually negotiate. `openssl ciphers -tls1`
# can't be used: it lists ciphers even where the security level refuses the protocol at
# handshake time. So run a real loopback handshake per version against a throwaway
# s_server. TLS 1.2 is the positive control - if it fails the probe itself is broken and
# everything is reported as null (unknown) instead of a misleading "disabled".
TLS_JSON='{"tls10_enabled": null, "tls11_enabled": null, "tls12_enabled": null, "tls13_enabled": null}'
if command -v openssl >/dev/null 2>&1; then
    TLS_DIR=$(mktemp -d 2>/dev/null)
    if [ -n "$TLS_DIR" ] && openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes \
            -keyout "$TLS_DIR/k.pem" -out "$TLS_DIR/c.pem" -days 1 -subj /CN=localhost >/dev/null 2>&1; then
        TLS_PORT=$((20000 + RANDOM % 20000))
        openssl s_server -quiet -accept "$TLS_PORT" -cert "$TLS_DIR/c.pem" -key "$TLS_DIR/k.pem" </dev/null >/dev/null 2>&1 &
        TLS_SRV=$!
        sleep 1
        tls_try() { echo | timeout 5 openssl s_client -connect "127.0.0.1:$TLS_PORT" "-$1" 2>/dev/null | grep -q 'New, TLSv'; }
        if kill -0 "$TLS_SRV" 2>/dev/null && tls_try tls1_2; then
            TLS_JSON=$(jq -n \
                --argjson t10 "$(jbool tls_try tls1)" --argjson t11 "$(jbool tls_try tls1_1)" \
                --argjson t13 "$(jbool tls_try tls1_3)" \
                '{tls10_enabled: $t10, tls11_enabled: $t11, tls12_enabled: true, tls13_enabled: $t13}')
        fi
        kill "$TLS_SRV" 2>/dev/null; wait "$TLS_SRV" 2>/dev/null
    fi
    [ -n "$TLS_DIR" ] && rm -rf "$TLS_DIR"
fi

CONFIG_JSON=$(jq -n --argjson base "$CONFIG_JSON" --argjson checks "$CHECKS_JSON" --argjson tls "$TLS_JSON" \
    '($checks | map(select(.status == "pass")) | length) as $p | ($checks | map(select(.status == "fail")) | length) as $f
     | {baseline: "VORA Ubuntu baseline v1 (CIS-aligned)",
        compliance_score_percent: (if ($p + $f) > 0 then ((($p / ($p + $f)) * 1000 | round) / 10) else null end),
        checks: $checks} + $base + {tls: $tls}')

# --- A.8.18 privileged utilities ---
if unit_active fapolicyd; then ALLOW=true; ALLOW_PRODUCT="fapolicyd"; else ALLOW=false; ALLOW_PRODUCT=""; fi
SUDOERS_JSON='[]'
[ "$IS_ROOT" = true ] && SUDOERS_JSON=$(cat /etc/sudoers /etc/sudoers.d/* 2>/dev/null | grep -vE '^\s*(#|Defaults|$)' | jq -R . | jq -s '.')
TOOLS_JSON=$(for tool in wireshark tcpdump nmap ncat nc gdb strace; do
    P=$(command -v "$tool" 2>/dev/null) || continue
    P=$(readlink -f "$P")
    # "restricted" = not executable by users outside the owner/group
    if [ $(( 8#$(stat -c %a "$P") & 1 )) -eq 0 ]; then R=true; else R=false; fi
    jq -n --arg n "$tool" --argjson r "$R" '{name: $n, restricted: $r}'
done | jq -s '.')
[ -z "$TOOLS_JSON" ] && TOOLS_JSON='[]'
PRIV_JSON=$(jq -n --argjson allow "$ALLOW" --argjson product "$(jstr "$ALLOW_PRODUCT")" --argjson sudoers "$SUDOERS_JSON" \
    --arg mac "$MAC_STATE" --argjson tools "$TOOLS_JSON" \
    '{allowlisting_enforced: $allow, allowlisting_product: $product, sudoers_entries: $sudoers,
      mandatory_access_control: $mac, privileged_tools_present: $tools}')

# --- A.8.20 network ---
WIFI_DEV=$(nmcli -t -f DEVICE,TYPE device 2>/dev/null | awk -F: '$2=="wifi" {print $1; exit}')
WIFI_RAW=$(nmcli -t -f ACTIVE,SECURITY dev wifi 2>/dev/null | awk -F: '$1=="yes" {print $2; exit}')
WIFI_SEC=""
if [ -n "$WIFI_DEV" ]; then
    case "$WIFI_RAW" in
        ""|"--") WIFI_SEC="Open" ;;
        *WEP*)   WIFI_SEC="WEP" ;;
        *)  KIND="Personal"; echo "$WIFI_RAW" | grep -q '802.1X' && KIND="Enterprise"
            if   echo "$WIFI_RAW" | grep -q 'WPA3'; then WIFI_SEC="WPA3-$KIND"
            elif echo "$WIFI_RAW" | grep -q 'WPA2'; then WIFI_SEC="WPA2-$KIND"
            else WIFI_SEC="WPA-$KIND"; fi ;;
    esac
fi
IFACES_JSON=$(ip -j addr 2>/dev/null | jq -c --arg wdev "$WIFI_DEV" --arg wsec "$WIFI_SEC" '
    [.[] | select(.ifname != "lo" and (.operstate == "UP" or .operstate == "UNKNOWN"))
     | select([.addr_info[]? | select(.family == "inet")] | length > 0)
     | {name: .ifname, ipv4: ([.addr_info[] | select(.family == "inet") | .local][0]), mac: (.address // null),
        wifi_security: (if .ifname == $wdev and $wsec != "" then $wsec else null end)}]' 2>/dev/null)
[ -z "$IFACES_JSON" ] && IFACES_JSON='[]'

DNS_LIST=$( { resolvectl dns 2>/dev/null; grep -E '^nameserver' /etc/resolv.conf 2>/dev/null; } | \
    grep -oE '([0-9]{1,3}\.){3}[0-9]{1,3}' | grep -vE '^127\.' | sort -u)
DNS_JSON=$(echo "$DNS_LIST" | awk 'NF' | jq -R . | jq -s '.')

VPN_ACTIVE=false
ip -o link show up 2>/dev/null | awk -F': ' '{print $2}' | grep -qE '^(wg[0-9]*|tun[0-9]+|tap[0-9]+|ppp[0-9]+|tailscale[0-9]*|CloudflareWARP|zt.*|vpn.*)' && VPN_ACTIVE=true
command -v warp-cli >/dev/null 2>&1 && warp-cli status 2>/dev/null | grep -qi 'Connected' && VPN_ACTIVE=true
NET_JSON=$(jq -n --argjson i "$IFACES_JSON" --argjson d "$DNS_JSON" --argjson v "$VPN_ACTIVE" \
    '{interfaces: $i, dns_servers: $d, vpn_or_ztna_active: $v}')

# --- A.8.23 web filtering ---
WF_ENABLED=false; WF_PRODUCT=""; WF_APPLIED=false
if command -v warp-cli >/dev/null 2>&1; then
    WF_PRODUCT="Cloudflare Gateway (WARP)"; WF_ENABLED=$(jbool unit_active warp-svc)
    # Gateway policy only applies when connected AND enrolled in a Zero Trust organization
    if warp-cli status 2>/dev/null | grep -qi 'Connected' && warp-cli registration show 2>/dev/null | grep -qi 'Organization'; then WF_APPLIED=true; fi
else
    for pair in "gpd:Palo Alto GlobalProtect" "stagentd:Netskope" "zsaservice:Zscaler"; do
        if unit_active "${pair%%:*}"; then WF_ENABLED=true; WF_PRODUCT="${pair#*:}"; WF_APPLIED=null; break; fi
    done
    if [ "$WF_ENABLED" = false ] && [ -n "$DNS_LIST" ]; then
        # DNS-level filtering: policy applies only if EVERY resolver in use is a filtering one
        FILTER_DNS='^(1\.1\.1\.2|1\.0\.0\.2|1\.1\.1\.3|1\.0\.0\.3|9\.9\.9\.9|149\.112\.112\.112|208\.67\.222\.222|208\.67\.220\.220|185\.228\.168\.(9|168)|185\.228\.169\.(9|168))$'
        HITS=$(echo "$DNS_LIST" | grep -cE "$FILTER_DNS"); TOTAL=$(echo "$DNS_LIST" | grep -c .)
        if [ "$HITS" -gt 0 ]; then
            WF_ENABLED=true; WF_PRODUCT="DNS filtering resolver"
            [ "$HITS" = "$TOTAL" ] && WF_APPLIED=true || WF_APPLIED=false
        fi
    fi
fi
WEBFILTER_JSON=$(jq -n --argjson e "$WF_ENABLED" --argjson p "$(jstr "$WF_PRODUCT")" --argjson a "$WF_APPLIED" \
    '{enabled: $e, product: $p, policy_applied: $a}')

# --- logs (journald, last 24h) ---
JOURNAL_READABLE=false
journalctl -n 1 -o json --no-pager 2>/dev/null | grep -q '__REALTIME_TIMESTAMP' && JOURNAL_READABLE=true
EVENTS_JSON=null; RETENTION=null; HEALTH='[]'
if [ "$JOURNAL_READABLE" = true ]; then
    EVENTS_JSON=$(journalctl -t sshd -t sudo -t useradd -t usermod -t gpasswd -t groupadd --since "24 hours ago" \
        -o json --no-pager 2>/dev/null | jq -c -R --arg host "$HOSTNAME" '
        fromjson? | (.MESSAGE | if type == "string" then . else "" end) as $m
        | (.__REALTIME_TIMESTAMP | tonumber / 1000000 | floor | todate) as $ts
        | (.SYSLOG_IDENTIFIER // "") as $id
        | if   ($m | test("Failed password for|Invalid user|Failed publickey")) then
            ($m | capture("(Failed password for (invalid user )?|Invalid user |Failed publickey for (invalid user )?)(?<u>[^ ]+) from (?<ip>[0-9a-fA-F:.]+)")? // {u: null, ip: null}) as $c
            | {timestamp_utc: $ts, source: "linux-journal", event_id: null, category: "failed_logon", user: $c.u, source_ip: $c.ip, action: "logon", object: $host, outcome: "failure"}
          elif ($id == "sudo" and ($m | test("authentication failure"))) then
            {timestamp_utc: $ts, source: "linux-journal", event_id: null, category: "failed_logon", user: ((($m | capture("user=(?<u>[^ ]+)$")?) // {u: null}).u), source_ip: null, action: "sudo", object: $host, outcome: "failure"}
          elif ($id == "useradd" and ($m | test("new user:"))) then
            {timestamp_utc: $ts, source: "linux-journal", event_id: null, category: "user_created", user: null, source_ip: null, action: "create_user", object: ((($m | capture("name=(?<n>[^,]+)")?) // {n: null}).n), outcome: "success"}
          elif ($m | test("add .* to (shadow )?group")) then
            {timestamp_utc: $ts, source: "linux-journal", event_id: null, category: "group_membership_change", user: null, source_ip: null, action: "add_group_member", object: $m, outcome: "success"}
          else empty end' 2>/dev/null | head -100 | jq -s '.')
    [ -z "$EVENTS_JSON" ] && EVENTS_JSON='[]'

    OLDEST=$(journalctl -o json --no-pager 2>/dev/null | head -1 | jq -r '.__REALTIME_TIMESTAMP // empty' 2>/dev/null)
    [ -n "$OLDEST" ] && RETENTION=$(( ( $(date +%s) - OLDEST / 1000000 ) / 86400 ))

    LAST_US=$(journalctl -n 1 -o json --no-pager 2>/dev/null | jq -r '.__REALTIME_TIMESTAMP // empty')
    LAST_EPOCH=$(( LAST_US / 1000000 ))
    HEALTH=$(jq -n --arg last "$(date -u -d "@$LAST_EPOCH" +"%Y-%m-%dT%H:%M:%SZ")" --argjson silent "$(( $(date +%s) - LAST_EPOCH > 3600 ))" \
        '[{source: "linux-journal", last_event_utc: $last, silent_over_1h: ($silent == 1)}]')
fi
if unit_active auditd && [ -f /var/log/audit/audit.log ]; then
    AUD_EPOCH=$(stat -c %Y /var/log/audit/audit.log)
    HEALTH=$(jq -c --arg last "$(date -u -d "@$AUD_EPOCH" +"%Y-%m-%dT%H:%M:%SZ")" --argjson silent "$(( $(date +%s) - AUD_EPOCH > 3600 ))" \
        '. + [{source: "auditd", last_event_utc: $last, silent_over_1h: ($silent == 1)}]' <<<"$HEALTH")
fi
LOGS_JSON=$(jq -n --argjson r "$(jnum "$RETENTION")" --argjson e "$EVENTS_JSON" --argjson h "$HEALTH" \
    '{retention_days: $r, events: $e, log_source_health: $h}')

CONTROLS_JSON=$(jq -n \
    --argjson endpoint "$ENDPOINT_JSON" --argjson auth "$AUTH_JSON" --argjson malware "$MALWARE_JSON" \
    --argjson vuln "$VULN_JSON" --argjson config "$CONFIG_JSON" --argjson clock "$CLOCK_JSON" \
    --argjson priv "$PRIV_JSON" --argjson net "$NET_JSON" --argjson webfilter "$WEBFILTER_JSON" \
    '{"A.8.1_endpoint": $endpoint, "A.8.5_authentication": $auth, "A.8.7_malware": $malware,
      "A.8.8_vulnerabilities": $vuln, "A.8.9_configuration": $config, "A.8.17_clock_sync": $clock,
      "A.8.18_privileged_utilities": $priv, "A.8.20_network": $net, "A.8.23_web_filtering": $webfilter}')

# --- Assemble + send ---
PAYLOAD=$(jq -n \
    --arg hostname "$HOSTNAME" \
    --arg collected_at "$COLLECTED_AT" \
    --argjson patch "$PATCH_JSON" \
    --argjson antivirus "$ANTIVIRUS_JSON" \
    --argjson firewall "$FIREWALL_JSON" \
    --argjson users "$USERS_FULL_JSON" \
    --argjson software "$SOFTWARE_FULL_JSON" \
    --argjson device "$DEVICE_JSON" \
    --argjson controls "$CONTROLS_JSON" \
    --argjson logs "$LOGS_JSON" \
    '{schema_version: "1.0", standard: "ISO/IEC 27001:2022 Annex A.8", hostname: $hostname, collected_at: $collected_at,
      agent: {name: "vora-agent", version: "0.3.0"},
      patch: $patch, antivirus: $antivirus, firewall: $firewall, users: $users, software: $software,
      device: $device, controls: $controls, logs: $logs}')

CURL_AUTH=(-H "X-API-Key: $API_KEY")
[ -n "$ENROLL_TOKEN" ] && CURL_AUTH+=(-H "X-Enroll-Token: $ENROLL_TOKEN")

curl -s -X POST "${SERVER_URL%/}/evidence-collector/remote-status" \
    -H "Content-Type: application/json" \
    "${CURL_AUTH[@]}" \
    -d "$PAYLOAD" > /dev/null

# --- Register recurring cron job ---
if [ "$REGISTER" = true ]; then
    SCRIPT_PATH=$(readlink -f "$0")
    # The daily run must carry the same token, or only the first report would be tied to the organisation
    TOKEN_ARG=""
    [ -n "$ENROLL_TOKEN" ] && TOKEN_ARG=" --enroll-token \"$ENROLL_TOKEN\""
    CRON_LINE="0 */$INTERVAL_HOURS * * * root $SCRIPT_PATH --server-url \"$SERVER_URL\" --api-key \"$API_KEY\"$TOKEN_ARG"
    echo "$CRON_LINE" > /etc/cron.d/vora-remote-status
    chmod 600 /etc/cron.d/vora-remote-status   # holds the API key and enrollment token: root only
    echo "Cron job registered, runs every $INTERVAL_HOURS hour(s)."
fi