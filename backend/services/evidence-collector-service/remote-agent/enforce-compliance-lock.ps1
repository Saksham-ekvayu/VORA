<#
.SYNOPSIS
    Blocks new software installation (MSI-based) on this machine because it
    failed an organization compliance check.

.DESCRIPTION
    Sets the Windows "Disable Windows Installer" policy, which stops any
    .msi package from installing until this is reversed. This does NOT
    block plain .exe installers - it's a narrow, well-documented, easily
    reversible Windows policy, not a full software-restriction lockdown.
    Reverse it with unlock-compliance-lock.ps1.

    Run manually (via Action1 "Run Script" against one specific endpoint)
    AFTER a human has reviewed that machine's compliance status - this is
    intentionally not wired to run automatically on a failed check, since
    it changes what a real end user can install on their own machine.
#>

$ErrorActionPreference = "Stop"

$policyPath = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\Installer"

if (-not (Test-Path $policyPath)) {
    New-Item -Path $policyPath -Force | Out-Null
}

Set-ItemProperty -Path $policyPath -Name "DisableMSI" -Value 1 -Type DWord

Write-Output "Software installation (MSI) blocked on $env:COMPUTERNAME - organization compliance check failed."
Write-Output "To restore install capability, run unlock-compliance-lock.ps1 on this machine."
