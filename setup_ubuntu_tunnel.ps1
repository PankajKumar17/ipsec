# Connect Your Laptop to Ubuntu IPsec Tunnel
# Run on YOUR LAPTOP (10.221.108.81) as Administrator

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "LAPTOP TO UBUNTU IPSEC TUNNEL SETUP" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Local: 10.221.108.81 (Your Laptop)" -ForegroundColor Yellow
Write-Host "Remote: 10.221.108.85 (Ubuntu)" -ForegroundColor Yellow
Write-Host ""

Write-Host "[1/5] Creating IPsec tunnel rule..." -ForegroundColor Cyan
netsh advfirewall consec add rule name="UnifiedIPsec_to_Ubuntu" mode=tunnel endpoint1=10.221.108.81/32 endpoint2=10.221.108.85/32 localtunnelendpoint=10.221.108.81 remotetunnelendpoint=10.221.108.85 action=requireinrequireout auth1=computerpsk auth1psk="unified-ipsec-psk-2025-secure" qmsecmethods=ESP:SHA256-AES256 qmpfs=dhgroup14

if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: IPsec rule created!" -ForegroundColor Green
} else {
    Write-Host "ERROR: Failed to create IPsec rule" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "[2/5] Verifying rule configuration..." -ForegroundColor Cyan
netsh advfirewall consec show rule name="UnifiedIPsec_to_Ubuntu"

Write-Host ""
Write-Host "[3/5] Triggering IKE negotiation..." -ForegroundColor Cyan
ping 10.221.108.85 -n 4

Write-Host ""
Write-Host "[4/5] Waiting for negotiation..." -ForegroundColor Cyan
Start-Sleep -Seconds 5

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "TUNNEL STATUS VERIFICATION" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

Write-Host ""
Write-Host "[5/5] Checking Security Associations..." -ForegroundColor Cyan
Write-Host ""
Write-Host "Main Mode SA:" -ForegroundColor Yellow
netsh advfirewall monitor show mmsa all

Write-Host ""
Write-Host "Quick Mode SA:" -ForegroundColor Yellow
netsh advfirewall monitor show qmsa all

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "FINAL TEST" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
ping 10.221.108.85 -n 4

Write-Host ""
Write-Host "SETUP COMPLETE!" -ForegroundColor Green
Write-Host ""
Write-Host "Verify on Ubuntu:" -ForegroundColor Yellow
Write-Host "  sudo swanctl --list-sas" -ForegroundColor Cyan
Write-Host ""
