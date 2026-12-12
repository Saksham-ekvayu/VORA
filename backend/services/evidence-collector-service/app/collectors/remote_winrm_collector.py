import json
import logging
import os
from datetime import UTC, datetime

import winrm
from winrm.exceptions import WinRMError

from app.collectors.remote_status_store import save_remote_status
from app.utils.live_logs import add_live_log

logger = logging.getLogger(__name__)

# Runs entirely on THIS server against domain-joined machines that already
# have WinRM enabled (pushed once, domain-wide, via Group Policy). Nothing
# is installed or run by hand on the target laptop — it never does anything.
_COLLECT_STATUS_PS = r"""
# Get-HotFix's InstalledOn throws on machines whose locale/date format
# doesn't match its ScriptProperty's [DateTime]::Parse() - parse per-item
# defensively instead of letting Sort-Object/property access abort.
$lastHotfix = $null
try {
    $lastHotfix = Get-HotFix -ErrorAction Stop | Sort-Object -Property @{
        Expression = { try { [datetime]$_.InstalledOn } catch { [datetime]::MinValue } }
    } -Descending | Select-Object -First 1
} catch {}

$lastInstalledOn = $null
if ($lastHotfix) {
    try { $lastInstalledOn = ([datetime]$lastHotfix.InstalledOn).ToString("o") } catch { $lastInstalledOn = $null }
}

try {
    $mp = Get-MpComputerStatus
    $av = [PSCustomObject]@{
        product_name           = "Windows Defender"
        enabled                = [bool]$mp.AntivirusEnabled
        real_time_protection   = [bool]$mp.RealTimeProtectionEnabled
        signature_last_updated = if ($mp.AntivirusSignatureLastUpdated) { $mp.AntivirusSignatureLastUpdated.ToString("o") } else { $null }
    }
} catch {
    $product = (Get-CimInstance -Namespace "root/SecurityCenter2" -ClassName AntiVirusProduct | Select-Object -First 1).displayName
    $av = [PSCustomObject]@{
        product_name           = $product
        enabled                = $null
        real_time_protection   = $null
        signature_last_updated = $null
    }
}

$users = @()
try { $users = Get-LocalUser -ErrorAction Stop } catch {}

$userList = @($users | ForEach-Object {
    $lastLogon = $null
    try { if ($_.LastLogon) { $lastLogon = ([datetime]$_.LastLogon).ToString("o") } } catch {}
    [PSCustomObject]@{ name = $_.Name; enabled = [bool]$_.Enabled; last_logon = $lastLogon }
})
$mostActive = $userList | Where-Object { $_.last_logon } | Sort-Object last_logon -Descending | Select-Object -First 1
$currentUser = $null
try { $currentUser = (Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop).UserName } catch {}

$swRaw = @()
foreach ($p in @(
    'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
    'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
)) {
    try { $swRaw += Get-ItemProperty -Path $p -ErrorAction Stop } catch {}
}
$softwareList = @($swRaw | Where-Object { $_.DisplayName } | ForEach-Object {
    $installDate = $null
    if ($_.InstallDate) {
        try { $installDate = [datetime]::ParseExact($_.InstallDate, "yyyyMMdd", $null).ToString("o") }
        catch { $installDate = $_.InstallDate }
    }
    [PSCustomObject]@{
        name = $_.DisplayName; version = $_.DisplayVersion; publisher = $_.Publisher
        install_date = $installDate; install_location = $_.InstallLocation
    }
} | Sort-Object name -Unique)

$payload = [PSCustomObject]@{
    hostname     = $env:COMPUTERNAME
    collected_at = (Get-Date).ToUniversalTime().ToString("o")
    patch        = [PSCustomObject]@{
        last_hotfix_id       = $lastHotfix.HotFixID
        last_installed_on    = $lastInstalledOn
        pending_update_count = $null
    }
    antivirus    = $av
    firewall     = @(Get-NetFirewallProfile | ForEach-Object {
        [PSCustomObject]@{ name = $_.Name; enabled = [bool]$_.Enabled }
    })
    users        = [PSCustomObject]@{
        total_users            = $userList.Count
        currently_logged_in    = $currentUser
        most_active_user       = if ($mostActive) { $mostActive.name } else { $null }
        most_active_last_logon = if ($mostActive) { $mostActive.last_logon } else { $null }
        users                  = $userList
    }
    software     = [PSCustomObject]@{
        total_software = $softwareList.Count
        software        = $softwareList
    }
}

$payload | ConvertTo-Json -Depth 6 -Compress
"""


def _poll_host(host: str) -> dict | None:
    username = os.getenv("REMOTE_WINRM_USERNAME")
    password = os.getenv("REMOTE_WINRM_PASSWORD")

    if not username or not password:
        logger.warning("REMOTE_WINRM_USERNAME/PASSWORD not configured, skipping remote status poll")
        return None

    try:
        session = winrm.Session(host, auth=(username, password), transport="ntlm")
        response = session.run_ps(_COLLECT_STATUS_PS)

        if response.status_code != 0:
            raise RuntimeError(response.std_err.decode(errors="replace"))

        return json.loads(response.std_out.decode())

    except (OSError, RuntimeError, ValueError, TypeError, KeyError, WinRMError) as e:
        logger.exception("Failed to poll remote security status from '%s'", host)
        add_live_log(f"Failed to poll remote security status from '{host}': {e}")
        return None


def collect_remote_winrm_files(hosts: list[str]) -> list[dict]:
    """
    Deployment-pipeline entry point: for each configured deployment-point
    path (a hostname/IP), poll it over WinRM and hand back a "file" record
    the same shape local/aws/gitlab collectors return, so it flows through
    the normal save_deployment_document -> AI extraction -> compliance
    evaluation pipeline unchanged.

    The file_path carries a poll timestamp (unlike a static document path)
    so each recurring poll is treated as a new deployment document instead
    of being skipped by the pipeline's is_processed/mark_processed dedup.
    """
    files = []

    for host in hosts:
        payload = _poll_host(host)
        if not payload:
            continue

        saved_path = save_remote_status(payload["hostname"], payload)
        poll_time = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

        files.append(
            {
                "source": "remote_winrm",
                "file_name": f"{payload['hostname']}_{poll_time}.json",
                "file_path": f"winrm://{host}/{poll_time}",
                "saved_path": str(saved_path),
                "type": "file",
            }
        )

    return files
