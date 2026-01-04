# Configuration
$VpnName = "Linux-IPsec"
$ServerIP = "10.221.108.85"
$GatewayIP = "10.221.108.1"  # Change this if your WiFi gateway changes

# 1. Add the Safety Route (Prevents the "Spinning Circle" crash)
Write-Host "Adding Safety Route to prevent VPN Loop..." -ForegroundColor Cyan
route add $ServerIP mask 255.255.255.255 $GatewayIP metric 1

# 2. Connect the VPN
Write-Host "Connecting to $VpnName..." -ForegroundColor Green
rasdial $VpnName

# 3. Verify Connection
$Result = Get-VpnConnection -Name $VpnName
if ($Result.ConnectionStatus -eq "Connected") {
    Write-Host "✅ SUCCESS: Connected to VPN!" -ForegroundColor Green
    Write-Host "Testing Full Tunnel..."
    tracert -d -h 1 8.8.8.8
} else {
    Write-Host "❌ ERROR: Failed to connect." -ForegroundColor Red
}
