# Simple IPsec Tunnel for Windows Home Edition
# No WFP Required - Pure UDP Socket Implementation

param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("server", "client")]
    [string]$Mode = "server",
    
    [Parameter(Mandatory=$false)]
    [string]$PeerIP = "192.168.223.126",
    
    [Parameter(Mandatory=$false)]
    [int]$Port = 5500
)

$ErrorActionPreference = "Stop"

Write-Host @"

╔════════════════════════════════════════════════════════════════════════════╗
║         Windows Home Edition IPsec Tunnel - No WFP Required!               ║
╚════════════════════════════════════════════════════════════════════════════╝

Mode: $Mode
Port: $Port
$(if ($Mode -eq "client") { "Peer IP: $PeerIP" })

This implementation uses pure UDP sockets - works on ALL Windows editions!

═══════════════════════════════════════════════════════════════════════════════

"@

# Check Python
try {
    $pythonVersion = python --version 2>&1
    Write-Host "[OK] Python found: $pythonVersion" -ForegroundColor Green
}
catch {
    Write-Host "ERROR: Python not found!" -ForegroundColor Red
    Write-Host "Install from: https://www.python.org/" -ForegroundColor Yellow
    exit 1
}

# Navigate to agent directory
$agentPath = Join-Path $PSScriptRoot "agents\windows\src"
if (-not (Test-Path $agentPath)) {
    Write-Host "ERROR: Agent directory not found: $agentPath" -ForegroundColor Red
    exit 1
}

Write-Host "[OK] Agent directory found" -ForegroundColor Green

# Configure firewall (optional - shows command)
Write-Host "`nFirewall Configuration (optional):" -ForegroundColor Cyan
Write-Host "  Run this to allow UDP traffic:" -ForegroundColor Yellow
Write-Host "  New-NetFirewallRule -DisplayName 'IPsec UDP' -Direction Inbound -Protocol UDP -LocalPort $Port -Action Allow" -ForegroundColor Gray

Write-Host "`n═══════════════════════════════════════════════════════════════════════════════`n"

Push-Location $agentPath

if ($Mode -eq "server") {
    Write-Host "Starting PEER ENDPOINT (Server Mode)..." -ForegroundColor Cyan
    Write-Host "This will listen for incoming tunnel packets and echo them back.`n" -ForegroundColor Yellow
    Write-Host "═══════════════════════════════════════════════════════════════════════════════`n"
    
    try {
        python peer_endpoint.py $Port
    }
    catch {
        Write-Host "`nERROR: Failed to start peer endpoint: $_" -ForegroundColor Red
    }
}
else {
    Write-Host "Starting CLIENT (Test Sender)..." -ForegroundColor Cyan
    Write-Host "This will send test packets to $PeerIP`:$Port`n" -ForegroundColor Yellow
    Write-Host "═══════════════════════════════════════════════════════════════════════════════`n"
    
    try {
        python test_send_packet.py $PeerIP $Port
    }
    catch {
        Write-Host "`nERROR: Failed to send test packet: $_" -ForegroundColor Red
    }
}

Pop-Location

Write-Host "`n[OK] Done" -ForegroundColor Green
