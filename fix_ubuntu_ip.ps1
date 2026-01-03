# Fix IPsec Tunnel - Correct Ubuntu IP
# Run as Administrator

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "FIXING IPSEC TUNNEL WITH CORRECT IP" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Delete old incorrect rule
Write-Host "[1/3] Deleting incorrect rule..." -ForegroundColor Yellow
netsh advfirewall consec delete rule name="UnifiedIPsec_to_Ubuntu"
Write-Host "OK - Old rule deleted" -ForegroundColor Green

Write-Host ""
Write-Host "[2/3] Creating NEW rule with correct IP..." -ForegroundColor Cyan
Write-Host "  Your Laptop: 10.221.108.81" -ForegroundColor Gray
Write-Host "  Ubuntu: 192.168.137.108 (CORRECTED)" -ForegroundColor Green

netsh advfirewall consec add rule name="UnifiedIPsec_to_Ubuntu" mode=tunnel endpoint1=10.221.108.81/32 endpoint2=192.168.137.108/32 localtunnelendpoint=10.221.108.81 remotetunnelendpoint=192.168.137.108 action=requireinrequireout auth1=computerpsk auth1psk="unified-ipsec-psk-2025-secure" qmsecmethods=ESP:SHA256-AES256 qmpfs=dhgroup14

if ($LASTEXITCODE -eq 0) {
    Write-Host "SUCCESS: IPsec rule created with correct IP!" -ForegroundColor Green
} else {
    Write-Host "ERROR: Failed" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "[3/3] Triggering IKE negotiation..." -ForegroundColor Cyan
ping 192.168.137.108 -n 4

Write-Host ""
Write-Host "Waiting 5 seconds for negotiation..." -ForegroundColor Yellow
Start-Sleep -Seconds 5

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "CHECKING TUNNEL STATUS" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan

Write-Host ""
Write-Host "Main Mode SA:" -ForegroundColor Yellow
netsh advfirewall monitor show mmsa all

Write-Host ""
Write-Host "Quick Mode SA:" -ForegroundColor Yellow
netsh advfirewall monitor show qmsa all

Write-Host ""
Write-Host "==========================================" -ForegroundColor Green
Write-Host "NEXT: UPDATE UBUNTU CONFIG" -ForegroundColor Green
Write-Host "==========================================" -ForegroundColor Green
Write-Host ""
Write-Host "On Ubuntu (192.168.137.108), you need to update:" -ForegroundColor Yellow
Write-Host ""
Write-Host "sudo nano /etc/swanctl/conf.d/win-ikev2.conf" -ForegroundColor Cyan
Write-Host ""
Write-Host "Change to:" -ForegroundColor Yellow
Write-Host "  local_addrs = 192.168.137.108" -ForegroundColor Green
Write-Host "  remote_addrs = 10.221.108.81" -ForegroundColor Green
Write-Host ""
Write-Host "Then restart:" -ForegroundColor Yellow
Write-Host "  sudo swanctl --load-all" -ForegroundColor Cyan
Write-Host "  sudo swanctl --initiate --child win-ikev2" -ForegroundColor Cyan
Write-Host ""
