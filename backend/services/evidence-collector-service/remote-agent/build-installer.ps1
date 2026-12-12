<#
.SYNOPSIS
    Builds SecurityAgentSetup.exe from bootstrap.ps1, taking the server address and
    API key from the .env files instead of hardcoding them in the script.

.DESCRIPTION
    Values are read with the same precedence the deployment uses (first one found wins):
        -SecretsFile (default D:\vora-deploy\config\backend.env, or $env:VORA_SECRETS_FILE)
        ->  backend/deploy/.secrets.env
        ->  backend/shared/.env
        ->  evidence-collector-service/.env
    The committed .env files only hold REDACTED placeholders; the real X_API_KEY is in the
    first file, so run this on a machine that can read it.

      X_API_KEY            required - baked into the installer
      AGENT_DOWNLOAD_URL   the link used in the setup email; its scheme://host:port is the
                           server address baked into the installer, so the email link and
                           the installer can never disagree
      PORT                 only used if AGENT_DOWNLOAD_URL isn't set

    Server address precedence:  -ServerUrl  >  AGENT_DOWNLOAD_URL  >  this PC's LAN IP + PORT
    (the last is a guess - it prints a warning and the line to add to .env).

    bootstrap.ps1 itself is never modified: a temporary copy gets the values and is compiled
    with ps2exe, requesting administrator rights. The previous exe is backed up first.

    NOTE: ps2exe does not encrypt. Anyone holding SecurityAgentSetup.exe can extract the API
    key, so treat the exe like a credential and use a key that is only valid for this purpose.

.EXAMPLE
    .\build-installer.ps1
    .\build-installer.ps1 -ServerUrl http://192.168.1.50:7010
#>

param(
    [string]$ServerUrl,
    [string]$OutFile = (Join-Path $PSScriptRoot "SecurityAgentSetup.exe"),
    # Where the REAL secrets live (the committed .env files only hold REDACTED placeholders).
    # deploy/up.sh copies this file to deploy/.secrets.env, which docker-compose loads after
    # shared/.env - so its values win, and they win here too.
    [string]$SecretsFile = $(if ($env:VORA_SECRETS_FILE) { $env:VORA_SECRETS_FILE } else { "D:\vora-deploy\config\backend.env" }),
    [switch]$AllowLocalhost
)

$ErrorActionPreference = "Stop"

$serviceDir = Split-Path $PSScriptRoot -Parent
$sharedDir  = Join-Path (Split-Path (Split-Path $serviceDir -Parent) -Parent) "shared"

# --- read .env files, first value wins (same order as app/main.py) ---
$envVars = @{}
foreach ($file in @(
        $SecretsFile, (Join-Path (Split-Path $sharedDir -Parent) "deploy\.secrets.env"),
        (Join-Path $sharedDir ".env"),
        (Join-Path $serviceDir ".env"))) {
    if (-not (Test-Path $file)) { continue }
    foreach ($line in Get-Content $file) {
        if ($line -match '^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') {
            $key = $Matches[1]
            $val = $Matches[2]
            if ($val -match '^"(.*)"$' -or $val -match "^'(.*)'$") { $val = $Matches[1] }
            if (-not $envVars.ContainsKey($key) -and $val -ne "") { $envVars[$key] = $val }
        }
    }
}

# --- API key ---
$apiKey = $envVars["X_API_KEY"]
if (-not $apiKey) { throw "X_API_KEY not found in any .env file (looked in $sharedDir and $serviceDir)" }
# The committed .env files hold placeholders; the real value comes from the deploy secrets
# file or the deployment's environment. An installer built with a placeholder cannot authenticate.
if ($apiKey -match '^(REDACTED|CHANGE.?ME|YOUR.?KEY|<.*>|x+)$') {
    throw "X_API_KEY is a placeholder ('$apiKey'). The real key lives in the deploy secrets file ($SecretsFile - not found on this machine: $(-not (Test-Path $SecretsFile))). Build on the deploy machine, pass -SecretsFile <path>, or put the key in $(Join-Path $sharedDir '.env') and build again."
}

# --- server address ---
$source = $null
if ($ServerUrl) {
    $source = "-ServerUrl parameter"
} elseif ($envVars["AGENT_DOWNLOAD_URL"]) {
    $uri = [Uri]$envVars["AGENT_DOWNLOAD_URL"]
    $ServerUrl = "{0}://{1}" -f $uri.Scheme, $uri.Authority
    $source = ".env AGENT_DOWNLOAD_URL"
} else {
    $port = if ($envVars["PORT"]) { $envVars["PORT"] } else { "7010" }
    $route = Get-NetRoute -DestinationPrefix "0.0.0.0/0" -ErrorAction SilentlyContinue |
        Sort-Object { $_.RouteMetric + $_.InterfaceMetric } | Select-Object -First 1
    $ip = $null
    if ($route) {
        $ip = (Get-NetIPAddress -InterfaceIndex $route.InterfaceIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue |
            Select-Object -First 1).IPAddress
    }
    if (-not $ip) { throw "AGENT_DOWNLOAD_URL isn't set and no LAN address could be detected - pass -ServerUrl" }
    $ServerUrl = "http://${ip}:$port"
    $source = "this PC's LAN address (AGENT_DOWNLOAD_URL not set)"
    Write-Warning "Using $ServerUrl, guessed from this PC's network. If it changes (DHCP) the installer breaks."
    Write-Warning "Add this line to $(Join-Path $sharedDir '.env') so the setup email and the installer agree:"
    Write-Warning "    AGENT_DOWNLOAD_URL=$ServerUrl/evidence-collector/bootstrap-download"
}
$ServerUrl = $ServerUrl.TrimEnd('/')

$hostPart = ([Uri]$ServerUrl).Host
if (($hostPart -eq 'localhost' -or $hostPart -like '127.*') -and -not $AllowLocalhost) {
    throw "Refusing to build an installer that points at '$hostPart' - client machines can't reach it. Use -AllowLocalhost for a local test."
}

# --- generate the build copy of bootstrap.ps1 ---
$bootstrap = Join-Path $PSScriptRoot "bootstrap.ps1"
$text = Get-Content $bootstrap -Raw
function ConvertTo-PsLiteral([string]$s) { "'" + $s.Replace("'", "''") + "'" }

$urlPattern = '(?m)^\$ServerUrl\s*=\s*".*?"\s*$'
$keyPattern = '(?m)^\$ApiKey\s*=\s*".*?"\s*$'
foreach ($p in $urlPattern, $keyPattern) {
    if (([regex]::Matches($text, $p)).Count -ne 1) { throw "bootstrap.ps1 must contain exactly one line matching $p" }
}
$text = [regex]::Replace($text, $urlPattern, { '$ServerUrl      = ' + (ConvertTo-PsLiteral $ServerUrl) })
$text = [regex]::Replace($text, $keyPattern,  { '$ApiKey         = ' + (ConvertTo-PsLiteral $apiKey) })

$tmp = Join-Path $env:TEMP ("SecurityAgentSetup-build-" + [guid]::NewGuid().ToString("N") + ".ps1")
Set-Content -Path $tmp -Value $text -Encoding UTF8

try {
    if (-not (Get-Module -ListAvailable ps2exe)) {
        throw "The ps2exe module isn't installed. Run: Install-Module ps2exe -Scope CurrentUser"
    }
    Import-Module ps2exe

    # back up whatever is there now
    if (Test-Path $OutFile) {
        $backupDir = Join-Path (Split-Path $OutFile -Parent) "old-installers"
        New-Item -ItemType Directory -Force -Path $backupDir | Out-Null
        $backup = Join-Path $backupDir ("SecurityAgentSetup-{0}.exe" -f (Get-Date -Format "yyyyMMdd-HHmmss"))
        Copy-Item $OutFile $backup
        Write-Host "Backed up previous installer to $backup"
    }

    Invoke-ps2exe -inputFile $tmp -outputFile $OutFile -requireAdmin `
        -title "Security Agent Setup" -description "Installs the compliance monitoring agent" `
        -company "VORA" -version "0.3.0.0" | Out-Null
} finally {
    Remove-Item $tmp -Force -ErrorAction SilentlyContinue
}

if (-not (Test-Path $OutFile)) { throw "ps2exe did not produce $OutFile" }

# --- verify what was built (never prints the key) ---
$bytes = [IO.File]::ReadAllBytes($OutFile)
$content = [Text.Encoding]::Unicode.GetString($bytes) + [Text.Encoding]::ASCII.GetString($bytes)
$checks = [ordered]@{
    "server address baked in"          = $content.Contains($ServerUrl)
    "API key baked in"                 = $content.Contains($apiKey)
    "no RDP / remote-desktop code"     = -not ($content -match 'fDenyTSConnections|Remote Desktop Users|Enable-NetFirewallRule')
    "requests administrator rights"    = $content -match 'requireAdministrator'
}
Write-Host ""
Write-Host "Built $OutFile ($([math]::Round($bytes.Length / 1KB, 1)) KB)"
Write-Host "Server address : $ServerUrl   [from $source]"
Write-Host "API key        : taken from .env X_API_KEY ($($apiKey.Length) chars, not shown)"
$failed = $false
foreach ($name in $checks.Keys) {
    Write-Host ("  [{0}] {1}" -f $(if ($checks[$name]) { "ok" } else { "FAIL" }), $name)
    if (-not $checks[$name]) { $failed = $true }
}
if ($failed) { throw "Installer verification failed - do not distribute it." }
