# IPsec Tunnel Setup and Monitoring Script for Windows
# PowerShell script to configure and monitor IPsec tunnels

param(
    [Parameter(Mandatory=$false)]
    [ValidateSet("setup", "start", "stop", "status", "test", "monitor")]
    [string]$Action = "setup",
    
    [Parameter(Mandatory=$false)]
    [string]$Role = "device1"  # device1 or device2
)

$ErrorActionPreference = "Stop"

# Configuration
$STRONGSWAN_PATH = "C:\Program Files\strongSwan"
$IPSEC_CONF = "$STRONGSWAN_PATH\etc\ipsec.conf"
$IPSEC_SECRETS = "$STRONGSWAN_PATH\etc\ipsec.secrets"
$IPSEC_EXE = "$STRONGSWAN_PATH\bin\ipsec.exe"
$SERVICE_NAME = "strongSwan IPsec Service"

$DEVICE1_IP = "192.168.223.95"
$DEVICE2_IP = "192.168.223.126"
$PSK = "ChangeThisStrongPreSharedKey123!@#"
$TUNNEL_NAME = "demo-tunnel"

function Write-ColorOutput($ForegroundColor) {
    $fc = $host.UI.RawUI.ForegroundColor
    $host.UI.RawUI.ForegroundColor = $ForegroundColor
    if ($args) {
        Write-Output $args
    }
    $host.UI.RawUI.ForegroundColor = $fc
}

function Test-Administrator {
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($currentUser)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Install-strongSwan {
    Write-ColorOutput Yellow "`n=== Installing strongSwan ==="
    
    if (Test-Path $STRONGSWAN_PATH) {
        Write-ColorOutput Green "strongSwan is already installed at $STRONGSWAN_PATH"
        return $true
    }
    
    Write-ColorOutput Red "strongSwan is not installed!"
    Write-Host "Please download and install from: https://www.strongswan.org/download.html"
    Write-Host "Install to the default location: C:\Program Files\strongSwan"
    return $false
}

function Configure-Firewall {
    Write-ColorOutput Yellow "`n=== Configuring Windows Firewall ==="
    
    if (-not (Test-Administrator)) {
        Write-ColorOutput Red "Administrator privileges required for firewall configuration!"
        return $false
    }
    
    try {
        # Allow IKE (UDP 500)
        New-NetFirewallRule -DisplayName "IPsec IKE" -Direction Inbound -Protocol UDP -LocalPort 500 -Action Allow -ErrorAction SilentlyContinue
        Write-ColorOutput Green "✓ Allowed UDP 500 (IKE)"
        
        # Allow NAT-T (UDP 4500)
        New-NetFirewallRule -DisplayName "IPsec NAT-T" -Direction Inbound -Protocol UDP -LocalPort 4500 -Action Allow -ErrorAction SilentlyContinue
        Write-ColorOutput Green "✓ Allowed UDP 4500 (NAT-T)"
        
        # Allow ESP (Protocol 50)
        New-NetFirewallRule -DisplayName "IPsec ESP" -Direction Inbound -Protocol 50 -Action Allow -ErrorAction SilentlyContinue
        Write-ColorOutput Green "✓ Allowed ESP (Protocol 50)"
        
        return $true
    }
    catch {
        Write-ColorOutput Red "Failed to configure firewall: $_"
        return $false
    }
}

function Setup-IPsecConfig {
    Write-ColorOutput Yellow "`n=== Configuring IPsec ==="
    
    if (-not (Test-Administrator)) {
        Write-ColorOutput Red "Administrator privileges required!"
        return $false
    }
    
    # Determine local and remote based on role
    if ($Role -eq "device1") {
        $LOCAL_IP = $DEVICE1_IP
        $REMOTE_IP = $DEVICE2_IP
        $LOCAL_ID = "device1"
        $REMOTE_ID = "device2"
    }
    else {
        $LOCAL_IP = $DEVICE2_IP
        $REMOTE_IP = $DEVICE1_IP
        $LOCAL_ID = "device2"
        $REMOTE_ID = "device1"
    }
    
    # Create ipsec.conf
    $ipsecConf = @"
config setup
    charondebug="ike 2, knl 2, cfg 2, net 2"
    uniqueids=no

conn $TUNNEL_NAME
    auto=start
    type=tunnel
    keyexchange=ikev2
    
    # Local
    left=$LOCAL_IP
    leftsubnet=$LOCAL_IP/32
    leftid=$LOCAL_ID
    leftauth=psk
    
    # Remote
    right=$REMOTE_IP
    rightsubnet=$REMOTE_IP/32
    rightid=$REMOTE_ID
    rightauth=psk
    
    # Phase 1 (IKE)
    ike=aes256-sha256-modp2048!
    
    # Phase 2 (ESP)
    esp=aes256-sha256!
    
    # Lifetime
    ikelifetime=24h
    lifetime=8h
    
    # DPD
    dpdaction=restart
    dpddelay=30s
"@
    
    # Create ipsec.secrets
    $ipsecSecrets = "$LOCAL_ID $REMOTE_ID : PSK `"$PSK`""
    
    try {
        # Backup existing files
        if (Test-Path $IPSEC_CONF) {
            Copy-Item $IPSEC_CONF "$IPSEC_CONF.backup" -Force
            Write-ColorOutput Yellow "Backed up existing ipsec.conf"
        }
        
        if (Test-Path $IPSEC_SECRETS) {
            Copy-Item $IPSEC_SECRETS "$IPSEC_SECRETS.backup" -Force
            Write-ColorOutput Yellow "Backed up existing ipsec.secrets"
        }
        
        # Write new configuration
        Set-Content -Path $IPSEC_CONF -Value $ipsecConf -Encoding ASCII
        Write-ColorOutput Green "✓ Created $IPSEC_CONF"
        
        Set-Content -Path $IPSEC_SECRETS -Value $ipsecSecrets -Encoding ASCII
        Write-ColorOutput Green "✓ Created $IPSEC_SECRETS"
        
        Write-ColorOutput Green "`nConfiguration created for $LOCAL_ID -> $REMOTE_ID"
        return $true
    }
    catch {
        Write-ColorOutput Red "Failed to create configuration: $_"
        return $false
    }
}

function Start-IPsecService {
    Write-ColorOutput Yellow "`n=== Starting strongSwan Service ==="
    
    if (-not (Test-Administrator)) {
        Write-ColorOutput Red "Administrator privileges required!"
        return $false
    }
    
    try {
        $service = Get-Service -Name $SERVICE_NAME -ErrorAction SilentlyContinue
        
        if (-not $service) {
            Write-ColorOutput Red "strongSwan service not found!"
            Write-Host "Please install strongSwan first."
            return $false
        }
        
        if ($service.Status -eq "Running") {
            Write-ColorOutput Yellow "Restarting service..."
            Restart-Service -Name $SERVICE_NAME -Force
        }
        else {
            Write-ColorOutput Yellow "Starting service..."
            Start-Service -Name $SERVICE_NAME
        }
        
        Start-Sleep -Seconds 3
        
        $service = Get-Service -Name $SERVICE_NAME
        if ($service.Status -eq "Running") {
            Write-ColorOutput Green "✓ strongSwan service is running"
            return $true
        }
        else {
            Write-ColorOutput Red "✗ Failed to start service"
            return $false
        }
    }
    catch {
        Write-ColorOutput Red "Error: $_"
        return $false
    }
}

function Stop-IPsecService {
    Write-ColorOutput Yellow "`n=== Stopping strongSwan Service ==="
    
    if (-not (Test-Administrator)) {
        Write-ColorOutput Red "Administrator privileges required!"
        return $false
    }
    
    try {
        Stop-Service -Name $SERVICE_NAME -Force
        Write-ColorOutput Green "✓ strongSwan service stopped"
        return $true
    }
    catch {
        Write-ColorOutput Red "Error: $_"
        return $false
    }
}

function Get-TunnelStatus {
    Write-ColorOutput Yellow "`n=== Tunnel Status ==="
    
    if (-not (Test-Path $IPSEC_EXE)) {
        Write-ColorOutput Red "ipsec.exe not found at $IPSEC_EXE"
        return
    }
    
    try {
        & $IPSEC_EXE statusall
    }
    catch {
        Write-ColorOutput Red "Error getting status: $_"
    }
}

function Test-TunnelConnectivity {
    Write-ColorOutput Yellow "`n=== Testing Tunnel Connectivity ==="
    
    $REMOTE_IP = if ($Role -eq "device1") { $DEVICE2_IP } else { $DEVICE1_IP }
    
    Write-Host "`nPinging remote device: $REMOTE_IP"
    Test-Connection -ComputerName $REMOTE_IP -Count 5
    
    Write-ColorOutput Yellow "`n=== Checking Tunnel Status ==="
    Get-TunnelStatus
}

function Start-TunnelMonitor {
    Write-ColorOutput Yellow "`n=== Starting Tunnel Monitor ==="
    Write-Host "Press Ctrl+C to stop monitoring...`n"
    
    $REMOTE_IP = if ($Role -eq "device1") { $DEVICE2_IP } else { $DEVICE1_IP }
    
    while ($true) {
        Clear-Host
        Write-ColorOutput Cyan "=== IPsec Tunnel Monitor ==="
        Write-Host "Time: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')"
        Write-Host "Role: $Role"
        Write-Host "Remote: $REMOTE_IP`n"
        
        # Get tunnel status
        if (Test-Path $IPSEC_EXE) {
            & $IPSEC_EXE statusall
        }
        
        Write-Host "`n--- Connectivity Test ---"
        $ping = Test-Connection -ComputerName $REMOTE_IP -Count 1 -Quiet
        if ($ping) {
            Write-ColorOutput Green "✓ Remote device is reachable"
        }
        else {
            Write-ColorOutput Red "✗ Remote device is unreachable"
        }
        
        Write-Host "`nRefreshing in 10 seconds..."
        Start-Sleep -Seconds 10
    }
}

# Main script execution
Write-ColorOutput Cyan @"

========================================
IPsec Tunnel Setup Script
========================================
Action: $Action
Role: $Role
========================================

"@

switch ($Action) {
    "setup" {
        Write-Host "Setting up IPsec tunnel as $Role..."
        
        if (-not (Test-Administrator)) {
            Write-ColorOutput Red "`nThis script requires Administrator privileges!"
            Write-Host "Please run PowerShell as Administrator and try again."
            exit 1
        }
        
        # Check strongSwan installation
        if (-not (Install-strongSwan)) {
            exit 1
        }
        
        # Configure firewall
        Configure-Firewall | Out-Null
        
        # Setup IPsec configuration
        if (-not (Setup-IPsecConfig)) {
            exit 1
        }
        
        # Start service
        if (-not (Start-IPsecService)) {
            exit 1
        }
        
        Start-Sleep -Seconds 5
        
        # Show status
        Get-TunnelStatus
        
        Write-ColorOutput Green "`n✓ Setup completed successfully!"
        Write-Host "`nNext steps:"
        Write-Host "  1. Wait a few seconds for tunnel to establish"
        Write-Host "  2. Run: .\setup_tunnel.ps1 -Action status"
        Write-Host "  3. Test: .\setup_tunnel.ps1 -Action test"
    }
    
    "start" {
        Start-IPsecService
        Start-Sleep -Seconds 3
        Get-TunnelStatus
    }
    
    "stop" {
        Stop-IPsecService
    }
    
    "status" {
        Get-TunnelStatus
    }
    
    "test" {
        Test-TunnelConnectivity
    }
    
    "monitor" {
        Start-TunnelMonitor
    }
    
    default {
        Write-ColorOutput Red "Invalid action: $Action"
        Write-Host "Valid actions: setup, start, stop, status, test, monitor"
        exit 1
    }
}
