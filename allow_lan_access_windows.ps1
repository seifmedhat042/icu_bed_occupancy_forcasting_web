# Run this script from an elevated PowerShell window (Run as Administrator).
$ErrorActionPreference = 'Stop'
$ruleName = 'ICU Capacity Intelligence - Vite LAN access'
$existing = Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue
if (-not $existing) {
    New-NetFirewallRule `
        -DisplayName $ruleName `
        -Direction Inbound `
        -Action Allow `
        -Protocol TCP `
        -LocalPort 5173 `
        -Profile Private | Out-Null
    Write-Host 'Firewall rule created for private networks on TCP port 5173.' -ForegroundColor Green
} else {
    Write-Host 'Firewall rule already exists.' -ForegroundColor Green
}
Write-Host 'The FastAPI backend stays local on 127.0.0.1:8000; Vite proxies API and WebSocket requests.'
