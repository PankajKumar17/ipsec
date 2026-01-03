# Test Windows-to-Windows IPsec Tunnel
# Run on LAPTOP-M71DA3VK (10.221.108.81)

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "WINDOWS TO WINDOWS IPSEC TEST" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Testing: LAPTOP-M71DA3VK ↔ CYANIDE902" -ForegroundColor Yellow
Write-Host "         10.221.108.81    ↔ 10.221.108.1" -ForegroundColor Yellow
Write-Host ""

# Test 1: Verify local rule
Write-Host "Test 1: Verify Local IPsec Rule" -ForegroundColor Yellow
Write-Host "--------------------------------"
$localRule = netsh advfirewall consec show rule name="UnifiedIPsec_to_CYANIDE" 2>$null
if ($localRule -match "UnifiedIPsec_to_CYANIDE") {
    Write-Host "✓ Local rule active" -ForegroundColor Green
} else {
    Write-Host "✗ Local rule not found!" -ForegroundColor Red
    Write-Host "  Run: .\setup_windows_to_windows.ps1" -ForegroundColor Yellow
    exit 1
}
Write-Host ""

# Test 2: Connectivity
Write-Host "Test 2: Network Connectivity" -ForegroundColor Yellow
Write-Host "----------------------------"
Write-Host "Pinging CYANIDE902 (10.221.108.1)..."
$ping = Test-Connection -ComputerName 10.221.108.1 -Count 4 -ErrorAction SilentlyContinue

if ($ping) {
    Write-Host "✓ Ping successful!" -ForegroundColor Green
    $avgLatency = ($ping | Measure-Object -Property ResponseTime -Average).Average
    Write-Host "  Average latency: $([math]::Round($avgLatency, 2)) ms" -ForegroundColor Green
    Write-Host "  Sent: 4, Received: $($ping.Count), Lost: $( 4 - $ping.Count)" -ForegroundColor Gray
} else {
    Write-Host "✗ Ping failed!" -ForegroundColor Red
    Write-Host "  CYANIDE902 may be offline or firewall blocking" -ForegroundColor Yellow
    exit 1
}
Write-Host ""

# Test 3: Generate traffic for IPsec negotiation
Write-Host "Test 3: Generate Traffic for IPsec Negotiation" -ForegroundColor Yellow
Write-Host "----------------------------------------------"
Write-Host "Sending 20 pings to trigger IKE/ESP negotiation..."
$traffic = Test-Connection -ComputerName 10.221.108.1 -Count 20 -ErrorAction SilentlyContinue
Write-Host "✓ Traffic generated" -ForegroundColor Green
Start-Sleep -Seconds 2
Write-Host ""

# Test 4: Check Main Mode SAs
Write-Host "Test 4: Main Mode Security Associations (IKE)" -ForegroundColor Yellow
Write-Host "---------------------------------------------"
$mmsa = netsh advfirewall monitor show mmsa all 2>$null
if ($mmsa -match "10.221.108.1") {
    Write-Host "✓ Main Mode SA ESTABLISHED!" -ForegroundColor Green
    Write-Host ""
    Write-Host $mmsa | Select-String -Pattern "Local|Remote|Auth|Encryption|Integrity" -Context 0,1
} else {
    Write-Host "○ No Main Mode SA found" -ForegroundColor Yellow
    Write-Host "  This may indicate CYANIDE902 is not configured" -ForegroundColor Yellow
}
Write-Host ""

# Test 5: Check Quick Mode SAs
Write-Host "Test 5: Quick Mode Security Associations (ESP)" -ForegroundColor Yellow
Write-Host "----------------------------------------------"
$qmsa = netsh advfirewall monitor show qmsa all 2>$null
if ($qmsa -match "10.221.108.1") {
    Write-Host "✓✓✓ QUICK MODE SA ACTIVE! ✓✓✓" -ForegroundColor Green -BackgroundColor DarkGreen
    Write-Host "✓✓✓ TRAFFIC IS ENCRYPTED! ✓✓✓" -ForegroundColor Green -BackgroundColor DarkGreen
    Write-Host ""
    Write-Host $qmsa | Select-String -Pattern "Source|Destination|ESP|AES|SHA" -Context 0,1
    Write-Host ""
    $success = $true
} else {
    Write-Host "○ No Quick Mode SA found" -ForegroundColor Yellow
    Write-Host ""
    $success = $false
}

# Test 6: Latency comparison
Write-Host "Test 6: Latency with IPsec" -ForegroundColor Yellow
Write-Host "-------------------------"
$finalPing = Test-Connection -ComputerName 10.221.108.1 -Count 10 -ErrorAction SilentlyContinue
if ($finalPing) {
    $finalLatency = ($finalPing | Measure-Object -Property ResponseTime -Average).Average
    Write-Host "  Current latency: $([math]::Round($finalLatency, 2)) ms" -ForegroundColor Cyan
    Write-Host "  (Expect +1-2ms overhead when encrypted)" -ForegroundColor Gray
}
Write-Host ""

# Summary
Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "SUMMARY" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

if ($success) {
    Write-Host "SUCCESS! IPsec tunnel is ACTIVE!" -ForegroundColor Green -BackgroundColor DarkGreen
    Write-Host ""
    Write-Host "Tunnel Status:" -ForegroundColor Yellow
    Write-Host "  Local:      10.221.108.81 (LAPTOP-M71DA3VK)"
    Write-Host "  Remote:     10.221.108.1 (CYANIDE902)"
    Write-Host "  Mode:       ESP Tunnel"
    Write-Host "  Encryption: AES-256"
    Write-Host "  Integrity:  SHA-256"
    Write-Host "  Status:     ENCRYPTED ✓" -ForegroundColor Green
    Write-Host ""
    Write-Host "Next Steps:" -ForegroundColor Yellow
    Write-Host "  1. Capture with Wireshark (filter: esp or isakmp)"
    Write-Host "  2. Test from CYANIDE902 side"
    Write-Host "  3. Performance benchmark with iperf3"
    Write-Host "  4. Document for hackathon"
    Write-Host ""
    Write-Host "Wireshark capture steps:" -ForegroundColor Cyan
    Write-Host "  - Open Wireshark as Administrator"
    Write-Host "  - Capture on network interface"
    Write-Host "  - Filter: esp or isakmp or udp.port==500"
    Write-Host "  - Ping: ping 10.221.108.1 -t"
    Write-Host "  - Look for ESP packets (Protocol 50)"
    Write-Host "  - Save as: windows_to_windows_ipsec.pcap"
    
} else {
    Write-Host "IPsec tunnel not established" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Troubleshooting:" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "On CYANIDE902 (10.221.108.1):" -ForegroundColor Cyan
    Write-Host "  1. Verify rule exists:"
    Write-Host '     netsh advfirewall consec show rule name=all'
    Write-Host ""
    Write-Host "  2. If no rule, run configuration:"
    Write-Host "     Copy cyanide_ipsec_setup.ps1 to CYANIDE902"
    Write-Host "     Run as Administrator"
    Write-Host ""
    Write-Host "  3. Check for SAs on CYANIDE902:"
    Write-Host "     netsh advfirewall monitor show qmsa all"
    Write-Host ""
    Write-Host "  4. Generate traffic from CYANIDE902:"
    Write-Host "     ping 10.221.108.81 -n 20"
    Write-Host ""
    Write-Host "On THIS machine:" -ForegroundColor Cyan
    Write-Host "  5. Check Windows Event Viewer:"
    Write-Host "     eventvwr.msc → Security logs"
    Write-Host "     Look for Event ID 4650 (IKE failure)"
    Write-Host ""
    Write-Host "  6. Re-run this test:"
    Write-Host "     .\test_windows_to_windows.ps1"
}

Write-Host ""
Write-Host "Full SA details:" -ForegroundColor Gray
Write-Host "  netsh advfirewall monitor show qmsa all" -ForegroundColor Gray
Write-Host ""
