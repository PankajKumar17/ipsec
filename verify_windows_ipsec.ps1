# Windows IPsec Verification Script
# Check IPsec Connection Security Rule and Security Associations

Write-Host ""
Write-Host "========================================"
Write-Host "WINDOWS IPSEC STATUS CHECK"
Write-Host "========================================"
Write-Host ""

Write-Host "1. Connection Security Rules:" -ForegroundColor Yellow
Write-Host "   --------------------------"
netsh advfirewall consec show rule name=all
Write-Host ""

Write-Host "2. Main Mode SAs (IKE Phase 1):" -ForegroundColor Yellow
Write-Host "   ---------------------------"
netsh advfirewall monitor show mmsa all
Write-Host ""

Write-Host "3. Quick Mode SAs (ESP Phase 2):" -ForegroundColor Yellow
Write-Host "   ----------------------------"
netsh advfirewall monitor show qmsa all
Write-Host ""

Write-Host "4. Testing Connectivity:" -ForegroundColor Yellow
Write-Host "   --------------------"
$ping = Test-Connection -ComputerName 10.221.108.85 -Count 4 -Quiet -ErrorAction SilentlyContinue
if ($ping) {
    Write-Host "   Ping successful to 10.221.108.85" -ForegroundColor Green
    Write-Host "   IPsec should have negotiated - check SAs above" -ForegroundColor Green
} else {
    Write-Host "   Ping failed to 10.221.108.85" -ForegroundColor Yellow
    Write-Host "   Ensure Linux peer is online and configured" -ForegroundColor Yellow
}
Write-Host ""

Write-Host "========================================"
Write-Host "SUMMARY"
Write-Host "========================================"
Write-Host ""
Write-Host "If SAs show 'ESTABLISHED':" -ForegroundColor Green
Write-Host "  - IPsec tunnel is active"
Write-Host "  - Traffic is encrypted with AES-256"
Write-Host "  - Capture with Wireshark to see ESP packets"
Write-Host ""
Write-Host "If no SAs found:" -ForegroundColor Yellow
Write-Host "  - Configure Linux peer (run linux_strongswan_setup.sh)"
Write-Host "  - Generate traffic: ping 10.221.108.85"
Write-Host "  - Check logs: Get-WinEvent -LogName Security -MaxEvents 20"
Write-Host ""
