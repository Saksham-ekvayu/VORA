<#
Collects Windows patch / antivirus / firewall status from THIS machine and
POSTs it to the server's /evidence-collector/remote-status endpoint.

One-time setup on the target laptop (no install, built-in cmdlets only):

    .\collect-security-status.ps1 -ServerUrl "http://SERVER:7010" -ApiKey "<key>" -Register

That registers a Scheduled Task which re-runs this same script on its own
every -IntervalHours (default 24h) as the current user. To collect once
without registering a recurring task, just omit -Register.
#>

param(
    [Parameter(Mandatory = $true)][string]$ServerUrl,
    [Parameter(Mandatory = $true)][string]$ApiKey,
    [switch]$Register,
    # From the setup email: tells the server which organisation this machine belongs to, so nobody
    # has to register its hostname by hand. Sent with every report; empty = the old manual way.
    [string]$EnrollToken = "",
    [int]$IntervalHours = 24
)

$ErrorActionPreference = "Stop"

function Get-PatchStatus {
    # Get-HotFix's InstalledOn is a ScriptProperty that calls [DateTime]::Parse()
    # against the current culture, which throws on machines whose locale/date
    # format doesn't match the raw WMI string - sorting directly on it (or
    # even just reading it) can abort the whole pipeline. Parse defensively
    # per-item instead of letting Sort-Object/property access throw.
    $lastHotfix = $null
    try {
        $lastHotfix = Get-HotFix -ErrorAction Stop | Sort-Object -Property @{
            Expression = {
                try { [datetime]$_.InstalledOn } catch { [datetime]::MinValue }
            }
        } -Descending | Select-Object -First 1
    } catch {
        Write-Warning "Could not read installed hotfixes: $_"
    }

    $lastInstalledOn = $null
    if ($lastHotfix) {
        try { $lastInstalledOn = ([datetime]$lastHotfix.InstalledOn).ToString("o") } catch { $lastInstalledOn = $null }
    }

    $pendingCount = $null
    try {
        $session = New-Object -ComObject Microsoft.Update.Session
        $searcher = $session.CreateUpdateSearcher()
        $result = $searcher.Search("IsInstalled=0 and Type='Software'")
        $pendingCount = $result.Updates.Count

        # A.8.8: Windows Update knows the CVEs each pending update fixes. Severity is
        # MSRC's (Important->High, Moderate->Medium); detected = when Microsoft published
        # the update, a stable proxy for "first detected". SLA dates are computed server-side.
        $script:VulnScanTime = (Get-Date).ToUniversalTime().ToString("o")
        $findings = @()
        foreach ($u in $result.Updates) {
            $cves = @($u.CveIDs | Where-Object { $_ })
            if ($cves.Count -eq 0) { continue }
            $sev = switch ([string]$u.MsrcSeverity) {
                'Critical' { 'Critical' } 'Important' { 'High' } 'Moderate' { 'Medium' } 'Low' { 'Low' } default { 'Unknown' }
            }
            $fix = if ($u.KBArticleIDs.Count -gt 0) { "KB$($u.KBArticleIDs[0])" } else { $null }
            $detected = $null
            try { $detected = $u.LastDeploymentChangeTime.ToUniversalTime().ToString("o") } catch {}
            foreach ($cve in $cves) {
                $findings += [PSCustomObject]@{
                    cve               = $cve
                    package           = $u.Title
                    installed_version = $null
                    fixed_version     = $fix
                    cvss              = $null    # Windows Update doesn't expose CVSS
                    severity          = $sev
                    internet_facing   = $null
                    detected_utc      = $detected
                }
            }
        }
        $script:VulnFindings = @($findings | Select-Object -First 200)

        # Detail for ISO A.8.1 pending_updates (capped so the payload stays small)
        $script:PendingUpdates = @($result.Updates | Select-Object -First 50 | ForEach-Object {
            $kb = if ($_.KBArticleIDs.Count -gt 0) { "KB$($_.KBArticleIDs[0])" } else { $null }
            [PSCustomObject]@{
                id       = $kb
                title    = $_.Title
                severity = if ($_.MsrcSeverity) { [string]$_.MsrcSeverity } else { $null }
            }
        })
    } catch {
        Write-Warning "Could not query pending Windows updates: $_"
    }

    [PSCustomObject]@{
        last_hotfix_id       = $lastHotfix.HotFixID
        last_installed_on    = $lastInstalledOn
        pending_update_count = $pendingCount
    }
}

function Get-AntivirusStatus {
    try {
        $mp = Get-MpComputerStatus
        return [PSCustomObject]@{
            product_name             = "Windows Defender"
            enabled                  = [bool]$mp.AntivirusEnabled
            real_time_protection     = [bool]$mp.RealTimeProtectionEnabled
            signature_last_updated   = if ($mp.AntivirusSignatureLastUpdated) { $mp.AntivirusSignatureLastUpdated.ToString("o") } else { $null }
        }
    } catch {
        Write-Warning "Get-MpComputerStatus unavailable, falling back to SecurityCenter2: $_"
    }

    try {
        $av = Get-CimInstance -Namespace "root/SecurityCenter2" -ClassName AntiVirusProduct | Select-Object -First 1
        return [PSCustomObject]@{
            product_name           = $av.displayName
            enabled                = $null
            real_time_protection   = $null
            signature_last_updated = $null
        }
    } catch {
        Write-Warning "No antivirus status source available: $_"
        return [PSCustomObject]@{
            product_name           = $null
            enabled                = $null
            real_time_protection   = $null
            signature_last_updated = $null
        }
    }
}

function Get-FirewallStatus {
    Get-NetFirewallProfile | ForEach-Object {
        [PSCustomObject]@{
            name    = $_.Name
            enabled = [bool]$_.Enabled
        }
    }
}

function Get-UserActivityStatus {
    $users = @()
    try {
        $users = Get-LocalUser -ErrorAction Stop
    } catch {
        Write-Warning "Could not read local users: $_"
    }

    $userList = @($users | ForEach-Object {
        $lastLogon = $null
        try { if ($_.LastLogon) { $lastLogon = ([datetime]$_.LastLogon).ToString("o") } } catch {}

        [PSCustomObject]@{
            name       = $_.Name
            enabled    = [bool]$_.Enabled
            last_logon = $lastLogon
        }
    })

    $mostActive = $userList | Where-Object { $_.last_logon } | Sort-Object last_logon -Descending | Select-Object -First 1

    $currentUser = $null
    try { $currentUser = (Get-CimInstance -ClassName Win32_ComputerSystem -ErrorAction Stop).UserName } catch {}

    [PSCustomObject]@{
        total_users             = $userList.Count
        currently_logged_in     = $currentUser
        most_active_user        = if ($mostActive) { $mostActive.name } else { $null }
        most_active_last_logon  = if ($mostActive) { $mostActive.last_logon } else { $null }
        users                   = $userList
    }
}

function Get-SoftwareInventory {
    # Installed programs live under these 3 registry roots (native 64-bit,
    # 32-bit apps on 64-bit Windows via WOW6432Node, and per-user installs).
    # Entries with no DisplayName are patches/components, not real software.
    $regPaths = @(
        'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*',
        'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
    )

    $raw = @()
    foreach ($path in $regPaths) {
        try { $raw += Get-ItemProperty -Path $path -ErrorAction Stop } catch {}
    }

    $software = @($raw | Where-Object { $_.DisplayName } | ForEach-Object {
        # InstallDate is stored as a raw "yyyyMMdd" string, not a real date
        # type - parse defensively, same lesson as Get-HotFix's InstalledOn.
        $installDate = $null
        if ($_.InstallDate) {
            try { $installDate = [datetime]::ParseExact($_.InstallDate, "yyyyMMdd", $null).ToString("o") }
            catch { $installDate = $_.InstallDate }
        }

        [PSCustomObject]@{
            name              = $_.DisplayName
            version           = $_.DisplayVersion
            publisher         = $_.Publisher
            install_date      = $installDate
            install_location  = $_.InstallLocation
        }
    } | Sort-Object name -Unique)

    [PSCustomObject]@{
        total_software = $software.Count
        software        = $software
    }
}

# ---------------------------------------------------------------------------
# ISO/IEC 27001:2022 Annex A.8 - Phase 1 evidence
# Every reader is best-effort: anything that can't be read (not running as
# admin/SYSTEM, feature not installed) is reported as $null, never guessed.
# ---------------------------------------------------------------------------

function Get-RegValue {
    param([string]$Path, [string]$Name)
    try { (Get-ItemProperty -Path $Path -Name $Name -ErrorAction Stop).$Name } catch { $null }
}

function Get-DeviceInfo {
    param($Users)

    $cs = $null; $bios = $null; $os = $null
    try { $cs   = Get-CimInstance Win32_ComputerSystem  -ErrorAction Stop } catch {}
    try { $bios = Get-CimInstance Win32_BIOS            -ErrorAction Stop } catch {}
    try { $os   = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop } catch {}

    $cv    = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
    $build = Get-RegValue $cv 'CurrentBuild'
    $ubr   = Get-RegValue $cv 'UBR'

    # Enrolled in an MDM (Intune etc.) if an active enrollment has a provider other
    # than the built-in Windows ones, which exist on every machine.
    $builtIn = @('Local_Management', 'Local Authority', 'Cloud Authority', 'Deploy Authority')
    $mdm = $null
    try {
        $mdm = [bool](Get-ChildItem 'HKLM:\SOFTWARE\Microsoft\Enrollments' -ErrorAction Stop | Where-Object {
            $e = Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue
            $e.ProviderID -and ($builtIn -notcontains $e.ProviderID) -and $e.EnrollmentState -eq 1
        })
    } catch {}

    $arch = switch ($env:PROCESSOR_ARCHITECTURE) {
        'AMD64' { 'x64' } 'ARM64' { 'arm64' } 'x86' { 'x86' } default { $env:PROCESSOR_ARCHITECTURE }
    }

    $lastBoot = $null
    if ($os -and $os.LastBootUpTime) { $lastBoot = $os.LastBootUpTime.ToUniversalTime().ToString("o") }

    $recent = @()
    if ($Users -and $Users.users) {
        $recent = @($Users.users | Where-Object { $_.last_logon } |
            Sort-Object last_logon -Descending | Select-Object -First 5 | ForEach-Object {
                [PSCustomObject]@{
                    user     = $_.name
                    time_utc = ([datetime]$_.last_logon).ToUniversalTime().ToString("o")
                }
            })
    }

    [PSCustomObject]@{
        device_id            = Get-RegValue 'HKLM:\SOFTWARE\Microsoft\Cryptography' 'MachineGuid'
        hostname             = $env:COMPUTERNAME
        serial_number        = if ($bios) { $bios.SerialNumber } else { $null }
        manufacturer         = if ($cs) { $cs.Manufacturer } else { $null }
        model                = if ($cs) { $cs.Model } else { $null }
        os                   = [PSCustomObject]@{
            family       = "windows"
            name         = if ($os) { $os.Caption } else { $null }
            version      = Get-RegValue $cv 'DisplayVersion'
            build        = if ($build) { "$build.$ubr" } else { $null }
            architecture = $arch
        }
        assigned_user        = if ($cs) { $cs.UserName } else { $null }
        mdm_enrolled         = $mdm
        last_boot_utc        = $lastBoot
        last_checkin_utc     = (Get-Date).ToUniversalTime().ToString("o")
        last_logged_in_users = $recent
    }
}

function Get-DiskEncryptionStatus {
    try {
        $volumes = @(Get-BitLockerVolume -ErrorAction Stop | ForEach-Object {
            [PSCustomObject]@{
                mount             = $_.MountPoint
                encrypted         = ([string]$_.VolumeStatus -eq 'FullyEncrypted')
                protection_status = [string]$_.ProtectionStatus
            }
        })
        $system = $volumes | Where-Object { $_.mount -eq $env:SystemDrive } | Select-Object -First 1

        [PSCustomObject]@{
            enabled = if ($system) { [bool]$system.encrypted } else { $null }
            method  = "BitLocker"
            volumes = $volumes
        }
    } catch {
        Write-Warning "Could not read BitLocker status (needs admin/SYSTEM): $_"
        [PSCustomObject]@{ enabled = $null; method = $null; volumes = @() }
    }
}

function Get-EndpointControls {
    param($Patch)

    # Automatic Updates is on unless policy explicitly sets NoAutoUpdate=1.
    $noAutoUpdate = Get-RegValue 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU' 'NoAutoUpdate'
    $autoUpdate   = -not ($noAutoUpdate -eq 1)

    $lastPatchDate = $null
    if ($Patch -and $Patch.last_installed_on) { $lastPatchDate = ([string]$Patch.last_installed_on).Substring(0, 10) }

    $fw = @{ domain = $null; private = $null; public = $null }
    try {
        foreach ($p in Get-NetFirewallProfile) { $fw[$p.Name.ToLower()] = [bool]$p.Enabled }
    } catch {}

    # Machine-wide idle lock policy only: HKCU would be SYSTEM's hive when run as a scheduled task.
    $idleSecs = Get-RegValue 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' 'InactivityTimeoutSecs'
    $screenLock = [PSCustomObject]@{
        enabled         = if ($null -ne $idleSecs) { [int]$idleSecs -gt 0 } else { $null }
        timeout_minutes = if ($null -ne $idleSecs -and [int]$idleSecs -gt 0) { [math]::Round([int]$idleSecs / 60) } else { $null }
    }

    # Administrators group by well-known SID so it works on non-English Windows.
    $admins = $null
    try { $admins = @(Get-LocalGroupMember -SID 'S-1-5-32-544' -ErrorAction Stop | ForEach-Object { $_.Name }) } catch {
        Write-Warning "Could not read local administrators: $_"
    }

    $usbStart = Get-RegValue 'HKLM:\SYSTEM\CurrentControlSet\Services\USBSTOR' 'Start'
    $removable = @()
    try {
        $removable = @(Get-CimInstance Win32_DiskDrive -ErrorAction Stop |
            Where-Object { $_.InterfaceType -eq 'USB' -or $_.MediaType -eq 'Removable Media' } |
            ForEach-Object {
                [PSCustomObject]@{ model = $_.Model; size_gb = [math]::Round($_.Size / 1GB, 1) }
            })
    } catch {}

    [ordered]@{
        disk_encryption        = Get-DiskEncryptionStatus
        os_auto_update_enabled = $autoUpdate
        last_patch_date        = $lastPatchDate
        pending_updates        = @($script:PendingUpdates)
        firewall               = $fw
        screen_lock            = $screenLock
        local_admins           = $admins
        usb_storage            = [PSCustomObject]@{
            blocked                    = if ($null -ne $usbStart) { [int]$usbStart -eq 4 } else { $false }
            connected_removable_devices = $removable
        }
        remote_wipe_supported  = $null   # needs MDM/IdP, not readable from the endpoint
    }
}

function Get-BasicConfiguration {
    $deny = Get-RegValue 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server' 'fDenyTSConnections'

    $guestDisabled = $null
    try {
        $guest = Get-LocalUser -ErrorAction Stop | Where-Object { $_.SID.Value -like '*-501' } | Select-Object -First 1
        if ($guest) { $guestDisabled = -not [bool]$guest.Enabled }
    } catch {}

    $sshd = Get-Service -Name sshd -ErrorAction SilentlyContinue

    $ports = @()
    try {
        $names = @{}
        Get-Process | ForEach-Object { $names[[int]$_.Id] = $_.ProcessName }
        $ports = @(Get-NetTCPConnection -State Listen -ErrorAction Stop |
            ForEach-Object {
                [PSCustomObject]@{
                    port     = [int]$_.LocalPort
                    protocol = "tcp"
                    process  = $names[[int]$_.OwningProcess]
                }
            } | Sort-Object port, process -Unique)
    } catch {
        Write-Warning "Could not read listening ports: $_"
    }

    [ordered]@{
        guest_account_disabled = $guestDisabled
        rdp_enabled            = if ($null -ne $deny) { [int]$deny -eq 0 } else { $null }
        ssh_enabled            = [bool]($sshd -and $sshd.Status -eq 'Running')
        listening_ports        = $ports
    }
}

# ---------------------------------------------------------------------------
# Phase 2/3: A.8.5, A.8.7, A.8.8, A.8.9 baseline + TLS, A.8.18, A.8.20, A.8.23, logs
# ---------------------------------------------------------------------------

# Local security policy via secedit (needs admin/SYSTEM). Read once, cached.
function Get-SecPolicy {
    if ($null -ne $script:SecPolicyCache) { return $script:SecPolicyCache }
    $tmp = Join-Path $env:TEMP ("vora-secpol-" + [guid]::NewGuid().ToString("N") + ".inf")
    $map = @{}
    $ok = $false
    try {
        & secedit.exe /export /cfg $tmp /areas SECURITYPOLICY 2>$null | Out-Null
        if ($LASTEXITCODE -eq 0 -and (Test-Path $tmp)) {
            foreach ($line in Get-Content $tmp) {
                if ($line -match '^\s*([A-Za-z]+)\s*=\s*(.+?)\s*$') { $map[$Matches[1]] = $Matches[2] }
            }
            $ok = $true
        }
    } catch {} finally { Remove-Item $tmp -Force -ErrorAction SilentlyContinue }
    $script:SecPolicyCache = if ($ok) { $map } else { @{} }
    return $script:SecPolicyCache
}

function Get-SecPolicyInt {
    param([string]$Name)
    $v = (Get-SecPolicy)[$Name]
    if ($null -eq $v) { return $null }
    $n = 0
    if ([int]::TryParse($v, [ref]$n)) { return $n } else { return $null }
}

function Get-AuthenticationControls {
    $minLen  = Get-SecPolicyInt 'MinimumPasswordLength'
    $cplx    = Get-SecPolicyInt 'PasswordComplexity'
    $lockout = Get-SecPolicyInt 'LockoutBadCount'      # 0 = accounts never lock
    $idle    = Get-RegValue 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' 'InactivityTimeoutSecs'

    # MFA can't be proven from an endpoint; Windows Hello for Business (a PIN/biometric
    # bound to the device's TPM) is the only locally visible second factor. Only shown to
    # an interactive user, so this is $null when run as SYSTEM - the IdP is the authority.
    $mfa = $null
    try {
        $ds = (& dsregcmd.exe /status 2>$null | Out-String)
        if ($ds -match 'NgcSet\s*:\s*(YES|NO)') { $mfa = ($Matches[1] -eq 'YES') }
    } catch {}

    [ordered]@{
        password_policy = [PSCustomObject]@{
            min_length          = $minLen
            lockout_threshold   = $lockout
            complexity_required = if ($null -ne $cplx) { $cplx -eq 1 } else { $null }
        }
        idle_lock_minutes = if ($null -ne $idle -and [int]$idle -gt 0) { [math]::Round([int]$idle / 60) } else { $null }
        mfa_enrolled      = $mfa
    }
}

function Get-MalwareControls {
    $mp = $null
    try { $mp = Get-MpComputerStatus -ErrorAction Stop } catch {}

    $sense = Get-Service -Name Sense -ErrorAction SilentlyContinue
    $product = $null
    if ($sense -and $sense.Status -eq 'Running') { $product = "Microsoft Defender for Endpoint" }
    elseif ($mp -and $mp.AntivirusEnabled) { $product = "Microsoft Defender Antivirus" }
    else {
        try { $product = (Get-CimInstance -Namespace "root/SecurityCenter2" -ClassName AntiVirusProduct -ErrorAction Stop | Select-Object -First 1).displayName } catch {}
    }

    $detections = $null
    try {
        $names = @{}
        try { Get-MpThreat -ErrorAction Stop | ForEach-Object { $names[[string]$_.ThreatID] = $_.ThreatName } } catch {}
        $actions = @{ 1 = 'cleaned'; 2 = 'quarantined'; 3 = 'removed'; 6 = 'allowed'; 8 = 'user_defined'; 9 = 'none'; 10 = 'blocked' }
        $since = (Get-Date).AddDays(-30)
        $detections = @(Get-MpThreatDetection -ErrorAction Stop |
            Where-Object { $_.InitialDetectionTime -ge $since } | ForEach-Object {
                $id = [string]$_.ThreatID
                [PSCustomObject]@{
                    threat   = if ($names[$id]) { $names[$id] } else { "ThreatID:$id" }
                    action   = if ($actions[[int]$_.CleaningActionID]) { $actions[[int]$_.CleaningActionID] } else { 'unknown' }
                    time_utc = $_.InitialDetectionTime.ToUniversalTime().ToString("o")
                }
            })
    } catch {}

    $utc = { param($d) if ($d) { ([datetime]$d).ToUniversalTime().ToString("o") } else { $null } }

    [ordered]@{
        edr_product                 = $product
        edr_version                 = if ($mp) { $mp.AMProductVersion } else { $null }
        realtime_protection         = if ($mp) { [bool]$mp.RealTimeProtectionEnabled } else { $null }
        tamper_protection           = if ($mp) { [bool]$mp.IsTamperProtected } else { $null }
        signatures_last_updated_utc = if ($mp) { & $utc $mp.AntivirusSignatureLastUpdated } else { $null }
        last_full_scan_utc          = if ($mp) { & $utc $mp.FullScanEndTime } else { $null }
        detections_last_30d         = $detections
    }
}

function Get-VulnerabilityControls {
    # scan_time_utc stays $null when the Windows Update query failed, so the server
    # reports "unknown" instead of a misleading "scanned, nothing found".
    # (Assigned outside an if-expression on purpose: PowerShell turns an empty array
    # returned from an if-expression into $null, which would read as "scan failed".)
    $findings = $null
    if ($script:VulnScanTime) { $findings = @($script:VulnFindings) }

    [ordered]@{
        scan_time_utc = $script:VulnScanTime
        findings      = $findings
    }
}

function New-Check {
    param([string]$Id, [string]$Name, [string]$Expected, $Actual, $Pass)
    [PSCustomObject]@{
        check_id = $Id
        name     = $Name
        expected = $Expected
        actual   = if ($null -eq $Actual) { $null } else { [string]$Actual }
        status   = if ($null -eq $Pass) { 'unknown' } elseif ($Pass) { 'pass' } else { 'fail' }
    }
}

function Get-TlsStatus {
    $base  = 'HKLM:\SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL\Protocols'
    $build = [int](Get-RegValue 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' 'CurrentBuild')

    # $true / $false when the registry says so explicitly; otherwise $Default.
    function Resolve-Protocol([string]$Name, $Default) {
        $explicitOn = $false; $explicitOff = $false
        foreach ($side in 'Server', 'Client') {
            $p = "$base\$Name\$side"
            $en  = Get-RegValue $p 'Enabled'
            $dbd = Get-RegValue $p 'DisabledByDefault'
            if ($en -eq 1 -and $dbd -ne 1) { $explicitOn = $true }
            if ($en -eq 0 -or $dbd -eq 1) { $explicitOff = $true }
        }
        if ($explicitOn) { return $true }
        if ($explicitOff) { return $false }
        return $Default
    }

    # TLS 1.0/1.1 default depends on the Windows build, so "not configured" is reported
    # as unknown ($null) rather than guessed. 1.2 is on by default everywhere supported;
    # 1.3 ships enabled from Windows 11 / Server 2022 (build 20348+).
    [ordered]@{
        tls10_enabled = Resolve-Protocol 'TLS 1.0' $null
        tls11_enabled = Resolve-Protocol 'TLS 1.1' $null
        tls12_enabled = Resolve-Protocol 'TLS 1.2' $true
        tls13_enabled = Resolve-Protocol 'TLS 1.3' ($build -ge 20348)
    }
}

function Get-BaselineChecks {
    $checks = @()
    $sec = Get-SecPolicy
    $secOk = $sec.Count -gt 0
    $sys = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System'
    $lsa = 'HKLM:\SYSTEM\CurrentControlSet\Control\Lsa'

    $minLen = Get-SecPolicyInt 'MinimumPasswordLength'
    $checks += New-Check 'VORA-WIN-001' 'Minimum password length >= 14' '>=14' $minLen ($(if ($null -ne $minLen) { $minLen -ge 14 }))
    $cplx = Get-SecPolicyInt 'PasswordComplexity'
    $checks += New-Check 'VORA-WIN-002' 'Password must meet complexity requirements' '1' $cplx ($(if ($null -ne $cplx) { $cplx -eq 1 }))
    $maxAge = Get-SecPolicyInt 'MaximumPasswordAge'
    $checks += New-Check 'VORA-WIN-003' 'Maximum password age 1-365 days' '1..365' $maxAge ($(if ($null -ne $maxAge) { $maxAge -ge 1 -and $maxAge -le 365 }))
    $lock = Get-SecPolicyInt 'LockoutBadCount'
    $checks += New-Check 'VORA-WIN-004' 'Account lockout threshold 1-10' '1..10' $lock ($(if ($null -ne $lock) { $lock -ge 1 -and $lock -le 10 }))
    $hist = Get-SecPolicyInt 'PasswordHistorySize'
    $checks += New-Check 'VORA-WIN-005' 'Password history >= 24' '>=24' $hist ($(if ($null -ne $hist) { $hist -ge 24 }))

    $guestOff = $null
    try {
        $g = Get-LocalUser -ErrorAction Stop | Where-Object { $_.SID.Value -like '*-501' } | Select-Object -First 1
        if ($g) { $guestOff = -not [bool]$g.Enabled }
    } catch {}
    $checks += New-Check 'VORA-WIN-006' 'Guest account disabled' 'disabled' $guestOff $guestOff

    $smb1 = $null; $signing = $null
    try { $smb = Get-SmbServerConfiguration -ErrorAction Stop; $smb1 = [bool]$smb.EnableSMB1Protocol; $signing = [bool]$smb.RequireSecuritySignature } catch {}
    $checks += New-Check 'VORA-WIN-007' 'SMBv1 server disabled' 'disabled' $(if ($null -ne $smb1) { if ($smb1) { 'enabled' } else { 'disabled' } }) ($(if ($null -ne $smb1) { -not $smb1 }))
    $checks += New-Check 'VORA-WIN-008' 'SMB server signing required' 'required' $signing $signing

    $lua = Get-RegValue $sys 'EnableLUA'
    $checks += New-Check 'VORA-WIN-009' 'User Account Control enabled' '1' $lua ($lua -eq 1)
    $sd = Get-RegValue $sys 'PromptOnSecureDesktop'
    $checks += New-Check 'VORA-WIN-010' 'UAC prompts on the secure desktop' '1' $sd ($sd -eq 1)

    $auto = Get-RegValue 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer' 'NoDriveTypeAutoRun'
    $checks += New-Check 'VORA-WIN-011' 'AutoRun disabled on all drives' '255' $(if ($null -ne $auto) { $auto } else { 'not set' }) ($auto -eq 255)

    $lm = Get-RegValue $lsa 'LmCompatibilityLevel'
    $checks += New-Check 'VORA-WIN-012' 'NTLMv2 only (LmCompatibilityLevel >= 5)' '>=5' $(if ($null -ne $lm) { $lm } else { 'not set (OS default)' }) ($null -ne $lm -and $lm -ge 5)
    $anon = Get-RegValue $lsa 'RestrictAnonymous'
    $checks += New-Check 'VORA-WIN-013' 'Anonymous enumeration restricted' '>=1' $(if ($null -ne $anon) { $anon } else { 'not set (OS default)' }) ($null -ne $anon -and $anon -ge 1)
    $wd = Get-RegValue 'HKLM:\SYSTEM\CurrentControlSet\Control\SecurityProviders\WDigest' 'UseLogonCredential'
    $checks += New-Check 'VORA-WIN-014' 'WDigest cleartext credentials disabled' '0 or not set' $wd ($null -eq $wd -or $wd -eq 0)

    $rr = Get-Service -Name RemoteRegistry -ErrorAction SilentlyContinue
    $checks += New-Check 'VORA-WIN-015' 'Remote Registry service disabled' 'disabled' $(if ($rr) { $rr.StartType } else { 'not installed' }) (-not $rr -or [string]$rr.StartType -eq 'Disabled')

    $sb = $null
    try { $sb = [bool](Confirm-SecureBootUEFI -ErrorAction Stop) } catch {}
    $checks += New-Check 'VORA-WIN-016' 'Secure Boot enabled' 'enabled' $sb $sb

    $sbl = Get-RegValue 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell\ScriptBlockLogging' 'EnableScriptBlockLogging'
    $checks += New-Check 'VORA-WIN-017' 'PowerShell script block logging enabled' '1' $(if ($null -ne $sbl) { $sbl } else { 'not set' }) ($sbl -eq 1)

    $secLogKb = $null
    try { $secLogKb = [math]::Round((Get-WinEvent -ListLog Security -ErrorAction Stop).MaximumSizeInBytes / 1KB) } catch {}
    $checks += New-Check 'VORA-WIN-018' 'Security event log size >= 196608 KB' '>=196608' $secLogKb ($(if ($null -ne $secLogKb) { $secLogKb -ge 196608 }))

    $deny = Get-RegValue 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server' 'fDenyTSConnections'
    if ($deny -eq 0) {
        $nla = Get-RegValue 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp' 'UserAuthentication'
        $checks += New-Check 'VORA-WIN-019' 'RDP requires Network Level Authentication' '1' $nla ($nla -eq 1)
    } else {
        $checks += New-Check 'VORA-WIN-019' 'RDP requires Network Level Authentication' '1' 'RDP disabled' $true
    }

    $idle = Get-RegValue $sys 'InactivityTimeoutSecs'
    $checks += New-Check 'VORA-WIN-020' 'Machine inactivity limit 1-900 seconds' '1..900' $idle ($(if ($null -ne $idle) { [int]$idle -ge 1 -and [int]$idle -le 900 }))

    $llmnr = Get-RegValue 'HKLM:\SOFTWARE\Policies\Microsoft\Windows NT\DNSClient' 'EnableMulticast'
    $checks += New-Check 'VORA-WIN-021' 'LLMNR (multicast name resolution) disabled' '0' $(if ($null -ne $llmnr) { $llmnr } else { 'not set (OS default: on)' }) ($llmnr -eq 0)

    if (-not $secOk) { Write-Warning "secedit export unavailable (needs admin/SYSTEM) - password-policy checks reported as unknown" }
    return $checks
}

function Get-ConfigurationControls {
    $cfg    = Get-BasicConfiguration
    $checks = @(Get-BaselineChecks)
    $pass   = @($checks | Where-Object { $_.status -eq 'pass' }).Count
    $fail   = @($checks | Where-Object { $_.status -eq 'fail' }).Count

    $result = [ordered]@{
        baseline                 = "VORA Windows baseline v1 (CIS-aligned)"
        compliance_score_percent = if (($pass + $fail) -gt 0) { [math]::Round($pass / ($pass + $fail) * 100, 1) } else { $null }
        checks                   = $checks
    }
    foreach ($k in $cfg.Keys) { $result[$k] = $cfg[$k] }
    $result['tls'] = Get-TlsStatus
    $result
}

function Get-PrivilegedUtilityControls {
    $enforced = $false
    $products = @()
    $policyObj = $null

    try {
        $policyObj = Get-AppLockerPolicy -Effective -ErrorAction Stop
        $xml = [xml](Get-AppLockerPolicy -Effective -Xml -ErrorAction Stop)
        $active = @($xml.AppLockerPolicy.RuleCollection | Where-Object { $_.EnforcementMode -eq 'Enabled' -and $_.ChildNodes.Count -gt 0 })
        $svc = Get-Service -Name AppIDSvc -ErrorAction SilentlyContinue
        if ($active.Count -gt 0 -and $svc -and $svc.Status -eq 'Running') { $enforced = $true; $products += 'AppLocker' }
    } catch {}

    try {
        $dg = Get-CimInstance -Namespace 'root\Microsoft\Windows\DeviceGuard' -ClassName Win32_DeviceGuard -ErrorAction Stop
        if (@($dg.CodeIntegrityPolicyEnforcementStatus) -contains 2) { $enforced = $true; $products += 'WDAC (App Control)' }
    } catch {}

    $regeditBlocked = (Get-RegValue 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System' 'DisableRegistryTools') -in 1, 2

    $candidates = @(
        @{ name = 'regedit.exe';  paths = @("$env:windir\regedit.exe") },
        @{ name = 'wireshark';    paths = @("$env:ProgramFiles\Wireshark\Wireshark.exe") },
        @{ name = 'nmap';         paths = @("$env:ProgramFiles\Nmap\nmap.exe", "${env:ProgramFiles(x86)}\Nmap\nmap.exe") },
        @{ name = 'psexec.exe';   cmd = 'psexec.exe' },
        @{ name = 'ncat';         cmd = 'ncat.exe' }
    )

    $present = @()
    foreach ($c in $candidates) {
        $path = $null
        foreach ($p in @($c.paths)) { if ($p -and (Test-Path $p)) { $path = $p; break } }
        if (-not $path -and $c.cmd) {
            $found = Get-Command $c.cmd -ErrorAction SilentlyContinue | Select-Object -First 1
            if ($found) { $path = $found.Source }
        }
        if (-not $path) { continue }

        $restricted = $false
        if ($c.name -eq 'regedit.exe' -and $regeditBlocked) { $restricted = $true }
        elseif ($enforced -and $policyObj) {
            try {
                $d = Test-AppLockerPolicy -Path $path -User Everyone -PolicyObject $policyObj -ErrorAction Stop
                $restricted = ([string]$d.PolicyDecision -like 'Denied*')
            } catch {}
        }
        $present += [PSCustomObject]@{ name = $c.name; restricted = $restricted }
    }

    [ordered]@{
        allowlisting_enforced    = $enforced
        allowlisting_product     = if ($products.Count -gt 0) { $products -join ' + ' } else { $null }
        sudoers_entries          = @()
        privileged_tools_present = $present
    }
}

function Get-WifiSecurityMap {
    # Parses `netsh wlan show interfaces`. Labels are localized: on a non-English
    # Windows nothing matches and wifi_security is simply $null.
    $map = @{}
    try {
        $name = $null
        foreach ($line in (& netsh.exe wlan show interfaces 2>$null)) {
            if ($line -match '^\s*Name\s*:\s*(.+?)\s*$') { $name = $Matches[1] }
            elseif ($name -and $line -match '^\s*Authentication\s*:\s*(.+?)\s*$') { $map[$name] = $Matches[1] }
        }
    } catch {}
    $map
}

function Get-NetworkControls {
    $interfaces = @()
    $names = @()
    try {
        $wifi = Get-WifiSecurityMap
        foreach ($c in (Get-NetIPConfiguration -ErrorAction Stop | Where-Object { $_.NetAdapter.Status -eq 'Up' -and $_.IPv4Address })) {
            $names += $c.InterfaceAlias
            $interfaces += [PSCustomObject]@{
                name          = $c.InterfaceAlias
                ipv4          = @($c.IPv4Address)[0].IPAddress
                mac           = ([string]$c.NetAdapter.MacAddress) -replace '-', ':'
                wifi_security = $wifi[$c.InterfaceAlias]
            }
        }
    } catch { Write-Warning "Could not read network configuration: $_" }

    $dns = @()
    try {
        $dns = @(Get-DnsClientServerAddress -AddressFamily IPv4 -ErrorAction Stop |
            Where-Object { $names -contains $_.InterfaceAlias } |
            ForEach-Object { $_.ServerAddresses } | Where-Object { $_ } | Select-Object -Unique)
    } catch {}

    # "Active" means a tunnel is actually up: a connected VPN profile, or a VPN/ZTNA
    # virtual adapter in the Up state. A running service alone can be disconnected.
    $vpn = $false
    try {
        if (@(Get-VpnConnection -AllUserConnection -ErrorAction SilentlyContinue | Where-Object { $_.ConnectionStatus -eq 'Connected' }).Count -gt 0) { $vpn = $true }
        if (@(Get-VpnConnection -ErrorAction SilentlyContinue | Where-Object { $_.ConnectionStatus -eq 'Connected' }).Count -gt 0) { $vpn = $true }
        if (-not $vpn) {
            $pattern = 'WireGuard|WARP|Wintun|AnyConnect|GlobalProtect|Tailscale|Fortinet|OpenVPN|TAP-Windows|Zscaler|Netskope'
            if (@(Get-NetAdapter -ErrorAction Stop | Where-Object { $_.Status -eq 'Up' -and ($_.InterfaceDescription -match $pattern -or $_.Name -match $pattern) }).Count -gt 0) { $vpn = $true }
        }
    } catch { $vpn = $null }

    [ordered]@{
        interfaces         = $interfaces
        dns_servers        = $dns
        vpn_or_ztna_active = $vpn
    }
}

function Get-WebFilteringControls {
    $dnsProviders = @{
        'Cloudflare Gateway (DNS)' = @('1.1.1.2', '1.0.0.2', '1.1.1.3', '1.0.0.3')
        'Quad9'                    = @('9.9.9.9', '149.112.112.112')
        'Cisco Umbrella / OpenDNS' = @('208.67.222.222', '208.67.220.220')
        'CleanBrowsing'            = @('185.228.168.9', '185.228.169.9', '185.228.168.168', '185.228.169.168')
    }

    # 1) Agent-based filters
    $agents = @(
        @{ product = 'Cloudflare Gateway (WARP)'; service = 'warp-svc' },
        @{ product = 'Zscaler';                   service = 'ZSAService' },
        @{ product = 'Netskope';                  service = 'stAgentSvc' },
        @{ product = 'Palo Alto GlobalProtect';   service = 'PanGPS' }
    )
    foreach ($a in $agents) {
        $svc = Get-Service -Name $a.service -ErrorAction SilentlyContinue
        if (-not $svc) { continue }
        $running = ($svc.Status -eq 'Running')
        $applied = $null
        if ($a.service -eq 'warp-svc') {
            $cli = Get-Command warp-cli.exe -ErrorAction SilentlyContinue
            if (-not $cli) { $cli = Get-Item "$env:ProgramFiles\Cloudflare\Cloudflare WARP\warp-cli.exe" -ErrorAction SilentlyContinue }
            if ($cli) {
                try {
                    $exe = if ($cli.PSObject.Properties['Source']) { $cli.Source } else { $cli.FullName }
                    $status = (& $exe status 2>$null | Out-String)
                    $reg    = (& $exe registration show 2>$null | Out-String)
                    # Gateway policy only applies when connected AND enrolled in a Zero Trust organization
                    $applied = ($status -match 'Connected') -and ($reg -match 'Organization')
                } catch {}
            }
        }
        return [ordered]@{ enabled = $running; product = $a.product; policy_applied = if ($running) { $applied } else { $false } }
    }

    # 2) DNS-level filtering: policy applies only if EVERY resolver in use is a filtering one
    $dns = @((Get-NetworkControls).dns_servers)
    foreach ($provider in $dnsProviders.Keys) {
        $hits = @($dns | Where-Object { $dnsProviders[$provider] -contains $_ })
        if ($hits.Count -gt 0) {
            return [ordered]@{ enabled = $true; product = $provider; policy_applied = ($hits.Count -eq $dns.Count) }
        }
    }

    [ordered]@{ enabled = $false; product = $null; policy_applied = $false }
}

function Get-LogEvidence {
    $now = Get-Date
    $eventSpecs = @{
        4625 = @{ category = 'failed_logon';            action = 'logon';             outcome = 'failure' }
        4740 = @{ category = 'account_lockout';         action = 'lockout';           outcome = 'success' }
        4720 = @{ category = 'user_created';            action = 'create_user';       outcome = 'success' }
        4732 = @{ category = 'group_membership_change'; action = 'add_group_member';  outcome = 'success' }
        1102 = @{ category = 'log_cleared';             action = 'clear_audit_log';   outcome = 'success' }
    }

    function Get-EvData($xml, [string]$name) {
        $n = @($xml.Event.EventData.Data | Where-Object { $_.Name -eq $name }) | Select-Object -First 1
        if ($n) { return $n.'#text' } else { return $null }
    }

    $events = $null
    try {
        $raw = @(Get-WinEvent -FilterHashtable @{ LogName = 'Security'; Id = @($eventSpecs.Keys); StartTime = $now.AddHours(-24) } `
            -MaxEvents 100 -ErrorAction Stop)
        $events = @($raw | ForEach-Object {
            $spec = $eventSpecs[[int]$_.Id]
            $x = [xml]$_.ToXml()
            switch ([int]$_.Id) {
                4625 { $user = Get-EvData $x 'TargetUserName'; $obj = $env:COMPUTERNAME; $ip = Get-EvData $x 'IpAddress' }
                4740 { $user = Get-EvData $x 'TargetUserName'; $obj = Get-EvData $x 'TargetDomainName'; $ip = $null }
                4720 { $user = Get-EvData $x 'SubjectUserName'; $obj = Get-EvData $x 'TargetUserName'; $ip = $null }
                4732 { $user = Get-EvData $x 'SubjectUserName'; $obj = "$(Get-EvData $x 'MemberSid') -> $(Get-EvData $x 'TargetUserName')"; $ip = $null }
                1102 { $user = $x.Event.UserData.LogFileCleared.SubjectUserName; $obj = 'Security log'; $ip = $null }
            }
            [PSCustomObject]@{
                timestamp_utc = $_.TimeCreated.ToUniversalTime().ToString("o")
                source        = 'windows-security'
                event_id      = [int]$_.Id
                category      = $spec.category
                user          = $user
                source_ip     = if ($ip -and $ip -ne '-') { $ip } else { $null }
                action        = $spec.action
                object        = $obj
                outcome       = $spec.outcome
            }
        })
    } catch {
        # "No events were found" is a normal, healthy result - not an error
        if ($_.FullyQualifiedErrorId -like 'NoMatchingEventsFound*' -or $_.Exception.Message -like 'No events were found*') { $events = @() }
        else { Write-Warning "Could not read Security log (needs admin/SYSTEM): $_" }
    }

    # Retention = how far back the Security log actually reaches right now.
    $retention = $null
    try {
        $oldest = Get-WinEvent -LogName Security -Oldest -MaxEvents 1 -ErrorAction Stop
        $retention = [int][math]::Floor(((Get-Date).ToUniversalTime() - $oldest.TimeCreated.ToUniversalTime()).TotalDays)
    } catch {}

    $health = @()
    foreach ($src in @(@{ source = 'windows-security'; log = 'Security' }, @{ source = 'windows-system'; log = 'System' })) {
        $last = $null
        try { $last = (Get-WinEvent -LogName $src.log -MaxEvents 1 -ErrorAction Stop).TimeCreated } catch {}
        $health += [PSCustomObject]@{
            source          = $src.source
            last_event_utc  = if ($last) { $last.ToUniversalTime().ToString("o") } else { $null }
            silent_over_1h  = if ($last) { ($now - $last).TotalHours -gt 1 } else { $null }
        }
    }

    [ordered]@{
        retention_days    = $retention
        events            = $events
        log_source_health = $health
    }
}

function Get-ClockSyncStatus {
    $toleranceSeconds = 1.0

    $source = $null
    try {
        $raw = (& w32tm /query /source 2>$null | Out-String).Trim()
        # On failure (e.g. Windows Time service stopped) w32tm prints the error to stdout
        if ($LASTEXITCODE -eq 0 -and $raw) { $source = ($raw -split ',')[0] }
    } catch {}

    # w32tm output is localized; if the pattern doesn't match, offset stays $null.
    $offset = $null
    try {
        $status = & w32tm /query /status /verbose 2>$null | Out-String
        if ($LASTEXITCODE -ne 0) { $status = "" }
        if ($status -match 'Phase Offset:\s*(-?[\d\.,]+)\s*s') {
            $offset = [math]::Abs([double]::Parse(($Matches[1] -replace ',', '.'), [Globalization.CultureInfo]::InvariantCulture))
        }
    } catch {}

    $utc  = [TimeZoneInfo]::Local.GetUtcOffset([datetime]::Now)
    $sign = if ($utc.Ticks -lt 0) { '-' } else { '+' }

    [ordered]@{
        ntp_server       = $source
        time_zone        = "UTC$sign$($utc.ToString('hh\:mm'))"
        offset_seconds   = $offset
        within_tolerance = if ($null -ne $offset) { $offset -le $toleranceSeconds } else { $null }
    }
}

function Send-SecurityStatus {
    $patch = Get-PatchStatus
    $users = Get-UserActivityStatus

    $payload = [PSCustomObject]@{
        schema_version = "1.0"
        standard       = "ISO/IEC 27001:2022 Annex A.8"
        hostname       = $env:COMPUTERNAME
        collected_at   = (Get-Date).ToUniversalTime().ToString("o")
        agent          = [PSCustomObject]@{ name = "vora-agent"; version = "0.3.0" }
        patch          = $patch
        antivirus      = Get-AntivirusStatus
        firewall       = @(Get-FirewallStatus)
        users          = $users
        software       = Get-SoftwareInventory
        device         = Get-DeviceInfo -Users $users
        controls       = [ordered]@{
            'A.8.1_endpoint'              = Get-EndpointControls -Patch $patch
            'A.8.5_authentication'        = Get-AuthenticationControls
            'A.8.7_malware'               = Get-MalwareControls
            'A.8.8_vulnerabilities'       = Get-VulnerabilityControls
            'A.8.9_configuration'         = Get-ConfigurationControls
            'A.8.17_clock_sync'           = Get-ClockSyncStatus
            'A.8.18_privileged_utilities' = Get-PrivilegedUtilityControls
            'A.8.20_network'              = Get-NetworkControls
            'A.8.23_web_filtering'        = Get-WebFilteringControls
        }
        logs           = Get-LogEvidence
    }

    $json = $payload | ConvertTo-Json -Depth 10
    $uri = "$($ServerUrl.TrimEnd('/'))/evidence-collector/remote-status"

    $headers = @{ "X-API-Key" = $ApiKey }
    if ($EnrollToken) { $headers["X-Enroll-Token"] = $EnrollToken }

    Invoke-RestMethod -Uri $uri -Method Post -Body $json -ContentType "application/json" `
        -Headers $headers
}

function Register-RecurringTask {
    $taskName = "VORA-RemoteSecurityStatus"
    $scriptPath = $MyInvocation.PSCommandPath
    if (-not $scriptPath) { $scriptPath = $PSCommandPath }

    # The daily run must carry the same token, or only the first report would be tied to the organisation
    $tokenArg = if ($EnrollToken) { " -EnrollToken `"$EnrollToken`"" } else { "" }
    $action = New-ScheduledTaskAction -Execute "powershell.exe" `
        -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$scriptPath`" -ServerUrl `"$ServerUrl`" -ApiKey `"$ApiKey`"$tokenArg"

    $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddHours($IntervalHours) `
        -RepetitionInterval (New-TimeSpan -Hours $IntervalHours)

    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries `
        -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 1)

    # Elevated: run as SYSTEM with highest privileges - BitLocker, secedit, the Security
    # log etc. are unreadable from a standard-user task. Not elevated: try a task for the
    # current user, which Windows may refuse (it does on many managed machines).
    $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
        [Security.Principal.WindowsBuiltInRole]::Administrator)

    $taskArgs = @{ TaskName = $taskName; Action = $action; Trigger = $trigger; Settings = $settings; Force = $true }
    if ($isAdmin) {
        $taskArgs.Principal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    } else {
        Write-Warning "Not running as administrator: many checks (disk encryption, password policy, Security log...) will be reported as unknown. Re-run elevated for the full set."
    }

    # A failure here must NOT abort the script (ErrorActionPreference is Stop): the status
    # is still sent once below, so a non-admin install delivers a first report instead of
    # nothing. Only the recurring schedule is lost.
    try {
        Register-ScheduledTask @taskArgs `
            -Description "Sends patch/AV/firewall status to the VORA Evidence Collector Service every $IntervalHours hour(s)." | Out-Null
        Write-Host "Scheduled task '$taskName' registered, runs every $IntervalHours hour(s)."
    } catch {
        Write-Warning "Could not create the recurring scheduled task ($($_.Exception.Message.Trim())). Sending status once now; re-run this installer as administrator to enable the daily schedule."
    }
}

if ($Register) {
    Register-RecurringTask
}

Send-SecurityStatus
