# Configuration file for CYANIDE902 (10.221.108.1)
# Copy this file to CYANIDE902 and run as Administrator

# IPsec Connection Security Rule Configuration
# Tunnel to LAPTOP-M71DA3VK (10.221.108.81)

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "CYANIDE902 IPSEC CONFIGURATION" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# Check Administrator privileges
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "ERROR: Must run as Administrator!" -ForegroundColor Red
    Write-Host "Right-click PowerShell → Run as Administrator" -ForegroundColor Yellow
    Write-Host ""
    exit 1
}

Write-Host "✓ Running as Administrator" -ForegroundColor Green
Write-Host ""

Write-Host "Creating IPsec rule on CYANIDE902..." -ForegroundColor Yellow
Write-Host "  Local: 10.221.108.1 (CYANIDE902)"
Write-Host "  Remote: 10.221.108.81 (LAPTOP-M71DA3VK)"
Write-Host "  PSK: unified-ipsec-psk-2025-secure"
Write-Host "  Encryption: AES-256 + SHA-256"
Write-Host ""

# Create IPsec connection security rule
netsh advfirewall consec add rule name="UnifiedIPsec_to_Server" `
    mode=tunnel `
    endpoint1=10.221.108.1/32 `
    endpoint2=10.221.108.81/32 `
    localtunnelendpoint=10.221.108.1 `
    remotetunnelendpoint=10.221.108.81 `
    action=requireinrequireout `
    auth1=computerpsk `
    auth1psk="unified-ipsec-psk-2025-secure" `
    qmsecmethods=ESP:SHA256-AES256 `
    qmpfs=dhgroup14

if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ IPsec rule created successfully!" -ForegroundColor Green
} else {
    Write-Host "✗ Failed to create rule" -ForegroundColor Red
    exit 1
}
Write-Host ""

Write-Host "Verifying rule..." -ForegroundColor Yellow
netsh advfirewall consec show rule name="UnifiedIPsec_to_Server"
Write-Host ""

Write-Host "Testing connectivity to server (10.221.108.81)..." -ForegroundColor Yellow
$ping = Test-Connection -ComputerName 10.221.108.81 -Count 4 -ErrorAction SilentlyContinue

if ($ping) {
    Write-Host "✓ Ping successful to server!" -ForegroundColor Green
    $avgLatency = ($ping | Measure-Object -Property ResponseTime -Average).Average
    Write-Host "  Average latency: $([math]::Round($avgLatency, 2)) ms" -ForegroundColor Green
    Write-Host ""
    
    Write-Host "Waiting for IPsec negotiation..." -ForegroundColor Yellow
    Start-Sleep -Seconds 3
    
    Write-Host ""
    Write-Host "Checking Security Associations..." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Main Mode SAs:" -ForegroundColor Cyan
    netsh advfirewall monitor show mmsa all
    Write-Host ""
    Write-Host "Quick Mode SAs (ESP):" -ForegroundColor Cyan
    netsh advfirewall monitor show qmsa all
    
} else {
    Write-Host "✗ Cannot reach server (10.221.108.81)" -ForegroundColor Yellow
    Write-Host "  Check network connectivity" -ForegroundColor Yellow
}
Write-Host ""

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "CONFIGURATION COMPLETE" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "IPsec tunnel configured on CYANIDE902!" -ForegroundColor Green
Write-Host ""
Write-Host "Verification commands:" -ForegroundColor Yellow
Write-Host "  netsh advfirewall consec show rule name=all"
Write-Host "  netsh advfirewall monitor show qmsa all"
Write-Host "  ping 10.221.108.81"
Write-Host ""
Write-Host "Next: Run test from server (10.221.108.81)" -ForegroundColor Yellow
Write-Host ""
