# Windows to Windows IPsec Setup
# Test IPsec between two Windows machines

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "WINDOWS TO WINDOWS IPSEC CONFIGURATION" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

# Machine 1: LAPTOP-M71DA3VK (10.221.108.81) - Current machine
# Machine 2: CYANIDE902 (10.221.108.1)

Write-Host "Step 1: Creating IPsec rule on THIS machine (10.221.108.81)" -ForegroundColor Yellow
Write-Host "------------------------------------------------------------"
Write-Host ""

$ruleName = "UnifiedIPsec_to_CYANIDE"
Write-Host "Creating rule: $ruleName" -ForegroundColor Cyan
Write-Host "  Local: 10.221.108.81"
Write-Host "  Remote: 10.221.108.1 (CYANIDE902)"
Write-Host ""

# Create the rule
netsh advfirewall consec add rule name="$ruleName" `
    mode=tunnel `
    endpoint1=10.221.108.81/32 `
    endpoint2=10.221.108.1/32 `
    localtunnelendpoint=10.221.108.81 `
    remotetunnelendpoint=10.221.108.1 `
    action=requireinrequireout `
    auth1=computerpsk `
    auth1psk="unified-ipsec-psk-2025-secure" `
    qmsecmethods=ESP:SHA256-AES256 `
    qmpfs=dhgroup14

if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ Rule created successfully!" -ForegroundColor Green
} else {
    Write-Host "✗ Failed to create rule - ensure running as Administrator" -ForegroundColor Red
    exit 1
}
Write-Host ""

Write-Host "Step 2: Verify rule creation" -ForegroundColor Yellow
Write-Host "-----------------------------"
netsh advfirewall consec show rule name="$ruleName"
Write-Host ""

Write-Host "Step 3: Test connectivity to CYANIDE902" -ForegroundColor Yellow
Write-Host "---------------------------------------"
$ping = Test-Connection -ComputerName 10.221.108.1 -Count 2 -ErrorAction SilentlyContinue
if ($ping) {
    Write-Host "✓ CYANIDE902 (10.221.108.1) is online!" -ForegroundColor Green
    Write-Host ""
    Write-Host "==========================================" -ForegroundColor Green
    Write-Host "READY TO CONFIGURE CYANIDE902" -ForegroundColor Green
    Write-Host "==========================================" -ForegroundColor Green
} else {
    Write-Host "✗ Cannot reach CYANIDE902 (10.221.108.1)" -ForegroundColor Yellow
    Write-Host "  Ensure machine is online and on same network" -ForegroundColor Yellow
}
Write-Host ""

Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "NEXT: CONFIGURE CYANIDE902" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "On CYANIDE902 (10.221.108.1):" -ForegroundColor Yellow
Write-Host ""
Write-Host "1. Open PowerShell as Administrator"
Write-Host ""
Write-Host "2. Run this command:"
Write-Host ""
Write-Host 'netsh advfirewall consec add rule name="UnifiedIPsec_to_Server" mode=tunnel endpoint1=10.221.108.1/32 endpoint2=10.221.108.81/32 localtunnelendpoint=10.221.108.1 remotetunnelendpoint=10.221.108.81 action=requireinrequireout auth1=computerpsk auth1psk="unified-ipsec-psk-2025-secure" qmsecmethods=ESP:SHA256-AES256 qmpfs=dhgroup14' -ForegroundColor Cyan
Write-Host ""
Write-Host "3. Verify:"
Write-Host '   netsh advfirewall consec show rule name=all' -ForegroundColor Gray
Write-Host ""
Write-Host "4. Test from CYANIDE902:"
Write-Host "   ping 10.221.108.81" -ForegroundColor Gray
Write-Host ""
Write-Host "5. Check SAs from CYANIDE902:"
Write-Host "   netsh advfirewall monitor show qmsa all" -ForegroundColor Gray
Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "After configuring CYANIDE902, run from THIS machine:" -ForegroundColor Yellow
Write-Host "  .\test_windows_to_windows.ps1" -ForegroundColor Cyan
Write-Host ""
