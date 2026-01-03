# Native Windows IPsec Tunnel - Run Agent
# Simplified launcher for the Windows IPsec agent

param(
    [Parameter(Mandatory=$false)]
    [string]$PeerIP = "192.168.223.126",
    
    [Parameter(Mandatory=$false)]
    [int]$LocalPort = 5500,
    
    [Parameter(Mandatory=$false)]
    [int]$PeerPort = 5500,
    
    [Parameter(Mandatory=$false)]
    [string]$PSK = "test-shared-secret-123"
)

$ErrorActionPreference = "Stop"

Write-Host @"
╔════════════════════════════════════════════════════════════════════════════╗
║              Native Windows IPsec Agent - No strongSwan Required           ║
╚════════════════════════════════════════════════════════════════════════════╝

Configuration:
  • Peer IP: $PeerIP
  • Local Port: $LocalPort
  • Peer Port: $PeerPort
  • Pre-Shared Key: $PSK

═══════════════════════════════════════════════════════════════════════════════

"@

# Check if running as Administrator
$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "ERROR: This script requires Administrator privileges!" -ForegroundColor Red
    Write-Host "Please run PowerShell as Administrator and try again." -ForegroundColor Yellow
    exit 1
}

Write-Host "[OK] Running as Administrator" -ForegroundColor Green

# Check Python installation
try {
    $pythonVersion = python --version 2>&1
    Write-Host "[OK] Python found: $pythonVersion" -ForegroundColor Green
}
catch {
    Write-Host "ERROR: Python not found!" -ForegroundColor Red
    Write-Host "Please install Python 3.7+ from https://www.python.org/" -ForegroundColor Yellow
    exit 1
}

# Check if Wintun DLL exists
$wintunPath = Join-Path $PSScriptRoot "agents\windows\wintun.dll"
if (-not (Test-Path $wintunPath)) {
    Write-Host "WARNING: wintun.dll not found at $wintunPath" -ForegroundColor Yellow
    Write-Host "Download from: https://www.wintun.net/" -ForegroundColor Yellow
    Write-Host "Continuing without virtual adapter (WFP mode only)..." -ForegroundColor Yellow
}
else {
    Write-Host "[OK] Wintun DLL found" -ForegroundColor Green
}

# Navigate to agent directory
$agentPath = Join-Path $PSScriptRoot "agents\windows\src"
if (-not (Test-Path $agentPath)) {
    Write-Host "ERROR: Agent directory not found: $agentPath" -ForegroundColor Red
    exit 1
}

Write-Host "[OK] Agent directory found" -ForegroundColor Green

# Update test_create_tunnel.py with peer IP
$testTunnelPath = Join-Path $agentPath "test_create_tunnel.py"
if (Test-Path $testTunnelPath) {
    $content = Get-Content $testTunnelPath -Raw
    
    # Update PEER_ADDRESS
    $content = $content -replace 'PEER_ADDRESS = ".*?"', "PEER_ADDRESS = `"$PeerIP`""
    
    # Update PEER_PORT
    $content = $content -replace 'PEER_PORT = \d+', "PEER_PORT = $PeerPort"
    
    Set-Content $testTunnelPath -Value $content
    
    $peerConfig = "$PeerIP" + ":" + "$PeerPort"
    Write-Host "[OK] Updated peer configuration: $peerConfig" -ForegroundColor Green
}

Write-Host "`n═══════════════════════════════════════════════════════════════════════════════`n"
Write-Host "Starting Windows IPsec Agent..." -ForegroundColor Cyan
Write-Host "Press Ctrl+C to stop the tunnel`n"
Write-Host "═══════════════════════════════════════════════════════════════════════════════`n"

# Run the agent
Push-Location $agentPath
try {
    python test_create_tunnel.py
}
catch {
    Write-Host "`nERROR: Agent failed to start: $_" -ForegroundColor Red
}
finally {
    Pop-Location
}

Write-Host ""
Write-Host "[OK] Agent stopped" -ForegroundColor Green
