# ============================================================
# bootstrap.ps1 — single install for Pro/Enterprise fleet:
#   Downloads + registers the compliance collection agent.
# No parameters needed - run as administrator and done.
# This installer does NOT enable remote desktop or change any
# remote-access setting on the machine.
# ============================================================

# --- CONFIG: set before compiling ---
# ServerUrl must be an address the CLIENT machine can reach (not localhost).
$ServerUrl      = "http://localhost:7010"
$ApiKey         = "REDACTED"
# --------------------------------------

$ErrorActionPreference = "SilentlyContinue"

# The setup email's link downloads this file as SecurityAgentSetup-<token>.exe (a browser may add
# " (1)" for a repeat download). The token says which invitation - and so which organisation - this
# machine belongs to. Returns "" when the file has the plain name, e.g. an installer from before tokens.
function Get-EnrollToken([string]$FilePath) {
    $name = [IO.Path]::GetFileNameWithoutExtension($FilePath)
    if ($name -match '^SecurityAgentSetup-([A-Za-z0-9_-]{16,64})(?: \(\d+\))?$') { return $Matches[1] }
    return ""
}
$EnrollToken = Get-EnrollToken ([System.Diagnostics.Process]::GetCurrentProcess().MainModule.FileName)

# --- compliance agent ---
$installDir  = "$env:ProgramData\SecurityAgent"
$scriptPath  = Join-Path $installDir "collect-security-status.ps1"

New-Item -Path $installDir -ItemType Directory -Force | Out-Null
Invoke-WebRequest -Uri "$ServerUrl/evidence-collector/remote-agent-script" `
    -Headers @{ "X-API-Key" = $ApiKey } `
    -OutFile $scriptPath
$agentArgs = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $scriptPath,
    "-ServerUrl", $ServerUrl, "-ApiKey", $ApiKey, "-Register")
if ($EnrollToken) { $agentArgs += @("-EnrollToken", $EnrollToken) }
& powershell.exe @agentArgs