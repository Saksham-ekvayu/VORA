<#
.SYNOPSIS
    Reverses enforce-compliance-lock.ps1 - restores normal software
    installation capability on this machine.
#>

$ErrorActionPreference = "Stop"

$policyPath = "HKLM:\SOFTWARE\Policies\Microsoft\Windows\Installer"

if (Test-Path $policyPath) {
    Remove-ItemProperty -Path $policyPath -Name "DisableMSI" -ErrorAction SilentlyContinue
}

Write-Output "Software installation (MSI) restored on $env:COMPUTERNAME."
