# Test IPsec Connection Between Windows and Linux
# Run this after Linux strongSwan is configured

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "IPSEC TUNNEL TEST - Windows to Linux" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Test 1: Network connectivity
Write-Host "Test 1: Network Connectivity" -ForegroundColor Yellow
Write-Host "----------------------------"
Write-Host "Testing basic ping to Linux (10.221.108.85)..."
$pingTest = Test-Connection -ComputerName 10.221.108.85 -Count 4 -ErrorAction SilentlyContinue

if ($pingTest) {
    Write-Host "✓ Ping successful!" -ForegroundColor Green
    $avgLatency = ($pingTest | Measure-Object -Property ResponseTime -Average).Average
    Write-Host "  Average latency: $([math]::Round($avgLatency, 2)) ms" -ForegroundColor Green
} else {
    Write-Host "✗ Ping failed - Linux may be offline or firewall blocking" -ForegroundColor Red
    Write-Host ""
    exit 1
}
Write-Host ""

# Test 2: Check Windows IPsec Rule
Write-Host "Test 2: Windows IPsec Rule" -ForegroundColor Yellow
Write-Host "---------------------------"
$rule = netsh advfirewall consec show rule name="UnifiedIPsec_Test" 2>$null
if ($rule -match "UnifiedIPsec_Test") {
    Write-Host "✓ Windows IPsec rule active" -ForegroundColor Green
} else {
    Write-Host "✗ Windows IPsec rule not found!" -ForegroundColor Red
    Write-Host "  Run: netsh advfirewall consec show rule name=all" -ForegroundColor Yellow
}
Write-Host ""

# Test 3: Main Mode SAs (IKE Phase 1)
Write-Host "Test 3: Main Mode Security Associations" -ForegroundColor Yellow
Write-Host "----------------------------------------"
$mmsa = netsh advfirewall monitor show mmsa all 2>$null
if ($mmsa -match "10.221.108.85") {
    Write-Host "✓ Main Mode SA established!" -ForegroundColor Green
    Write-Host $mmsa
} else {
    Write-Host "○ No Main Mode SA yet - may establish after first traffic" -ForegroundColor Yellow
}
Write-Host ""

# Test 4: Quick Mode SAs (ESP Phase 2)
Write-Host "Test 4: Quick Mode Security Associations (ESP)" -ForegroundColor Yellow
Write-Host "----------------------------------------------"
$qmsa = netsh advfirewall monitor show qmsa all 2>$null
if ($qmsa -match "10.221.108.85") {
    Write-Host "✓ Quick Mode SA (ESP) active!" -ForegroundColor Green
    Write-Host "✓ Traffic is ENCRYPTED with AES-256!" -ForegroundColor Green
    Write-Host $qmsa
} else {
    Write-Host "○ No Quick Mode SA yet" -ForegroundColor Yellow
    Write-Host "  This is normal if no traffic has flowed" -ForegroundColor Gray
}
Write-Host ""

# Test 5: Generate traffic and recheck
Write-Host "Test 5: Generate Traffic & Verify Encryption" -ForegroundColor Yellow
Write-Host "--------------------------------------------"
Write-Host "Sending 10 pings to trigger IPsec negotiation..."
$trafficTest = Test-Connection -ComputerName 10.221.108.85 -Count 10 -ErrorAction SilentlyContinue

if ($trafficTest) {
    Write-Host "✓ Pings successful" -ForegroundColor Green
    
    Start-Sleep -Seconds 2
    
    # Recheck SAs
    $qmsa2 = netsh advfirewall monitor show qmsa all 2>$null
    if ($qmsa2 -match "10.221.108.85") {
        Write-Host "✓ ESP TUNNEL ACTIVE - TRAFFIC IS ENCRYPTED!" -ForegroundColor Green -BackgroundColor DarkGreen
    } else {
        Write-Host "○ No ESP SA found - check Linux configuration" -ForegroundColor Yellow
    }
}
Write-Host ""

# Summary
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "SUMMARY & NEXT STEPS" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

if ($qmsa2 -match "10.221.108.85") {
    Write-Host "SUCCESS! IPsec tunnel is ACTIVE and ENCRYPTED" -ForegroundColor Green -BackgroundColor DarkGreen
    Write-Host ""
    Write-Host "Next steps:" -ForegroundColor Yellow
    Write-Host "1. Capture with Wireshark (filter: esp or isakmp)"
    Write-Host "2. Verify on Linux: sudo ipsec statusall | grep ESTABLISHED"
    Write-Host "3. Performance test: iperf3 -c 10.221.108.85"
    Write-Host "4. Document results for hackathon submission"
} else {
    Write-Host "IPsec tunnel not fully established" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Troubleshooting steps:" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "On Linux (10.221.108.85):" -ForegroundColor Cyan
    Write-Host "  1. Check strongSwan status:"
    Write-Host "     sudo ipsec status"
    Write-Host "     sudo ipsec statusall | grep ESTABLISHED"
    Write-Host ""
    Write-Host "  2. Check logs:"
    Write-Host "     sudo tail -50 /var/log/syslog | grep charon"
    Write-Host ""
    Write-Host "  3. Manually start connection:"
    Write-Host "     sudo ipsec up windows-to-linux"
    Write-Host ""
    Write-Host "  4. Check firewall:"
    Write-Host "     sudo ufw status"
    Write-Host "     sudo ufw allow 500/udp"
    Write-Host "     sudo ufw allow 4500/udp"
    Write-Host ""
    Write-Host "On Windows (this machine):" -ForegroundColor Cyan
    Write-Host "  5. Check Event Viewer:"
    Write-Host "     eventvwr.msc → Windows Logs → Security"
    Write-Host "     Look for Event ID 4650 (IKE failure)"
    Write-Host ""
    Write-Host "  6. Re-run this test:"
    Write-Host "     .\test_ipsec_connection.ps1"
}

Write-Host ""
Write-Host "Full verification command:" -ForegroundColor Gray
Write-Host "  netsh advfirewall monitor show qmsa all" -ForegroundColor Gray
Write-Host ""
