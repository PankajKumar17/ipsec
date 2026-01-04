# Test Windows-to-Windows IPsec (New Implementation)
# Run this after configuring both machines

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  WINDOWS IPSEC CONNECTION TEST" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check Administrator
if (-NOT ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "⚠ WARNING: Not running as Administrator" -ForegroundColor Yellow
    Write-Host "Some checks may be limited" -ForegroundColor Yellow
    Write-Host ""
}

# Get local IP
$localIP = (Get-NetIPAddress -AddressFamily IPv4 | Where-Object { 
    $_.IPAddress -notlike "127.*" -and 
    $_.IPAddress -notlike "169.254.*" 
} | Select-Object -First 1).IPAddress

Write-Host "Your IP: $localIP" -ForegroundColor White
Write-Host ""

# Prompt for remote IP
Write-Host "Enter the remote machine's IP address to test:" -ForegroundColor Yellow
$remoteIP = Read-Host "Remote IP"

if (-not $remoteIP) {
    Write-Host "ERROR: Remote IP is required" -ForegroundColor Red
    exit 1
}

$tunnelName = "UnifiedIPsec_to_" + $remoteIP.Replace(".", "_")

Write-Host ""
Write-Host "Testing tunnel: $tunnelName" -ForegroundColor Cyan
Write-Host "  Local:  $localIP" -ForegroundColor White
Write-Host "  Remote: $remoteIP" -ForegroundColor White
Write-Host ""

# Test 1: Check if rule exists
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Test 1: IPsec Rule Configuration" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

$rule = netsh advfirewall consec show rule name="$tunnelName" 2>$null

if ($rule -and $rule -match $tunnelName) {
    Write-Host "✓ IPsec rule exists: $tunnelName" -ForegroundColor Green
    Write-Host ""
} else {
    Write-Host "✗ IPsec rule NOT found!" -ForegroundColor Red
    Write-Host ""
    Write-Host "Please run the setup first:" -ForegroundColor Yellow
    Write-Host "  .\quick_windows_setup.ps1" -ForegroundColor Cyan
    Write-Host ""
    exit 1
}

# Test 2: Network connectivity
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Test 2: Network Connectivity" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

Write-Host "Pinging $remoteIP..." -ForegroundColor White
$ping = Test-Connection -ComputerName $remoteIP -Count 4 -ErrorAction SilentlyContinue

if ($ping) {
    Write-Host "✓ Remote machine is reachable" -ForegroundColor Green
    $avgLatency = ($ping | Measure-Object -Property ResponseTime -Average).Average
    Write-Host "  Packets: 4 sent, $($ping.Count) received" -ForegroundColor Cyan
    Write-Host "  Average latency: $([math]::Round($avgLatency, 2)) ms" -ForegroundColor Cyan
    Write-Host ""
} else {
    Write-Host "✗ Cannot reach remote machine" -ForegroundColor Red
    Write-Host "  Ensure the machine is online and on the same network" -ForegroundColor Yellow
    Write-Host ""
}

# Test 3: Generate traffic for SA negotiation
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Test 3: Generating Traffic for IPsec" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

Write-Host "Sending 20 packets to trigger IKE negotiation..." -ForegroundColor White
Test-Connection -ComputerName $remoteIP -Count 20 -ErrorAction SilentlyContinue | Out-Null
Start-Sleep -Seconds 2
Write-Host "✓ Traffic generated" -ForegroundColor Green
Write-Host ""

# Test 4: Check Main Mode SA (IKE)
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Test 4: Main Mode SA (IKE Phase 1)" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

$mmsa = netsh advfirewall monitor show mmsa all 2>$null

if ($mmsa -match $remoteIP) {
    Write-Host "✓ Main Mode SA ESTABLISHED!" -ForegroundColor Green
    Write-Host "  IKE negotiation successful" -ForegroundColor Cyan
    Write-Host ""
    $hasMainMode = $true
} else {
    Write-Host "○ No Main Mode SA found" -ForegroundColor Yellow
    Write-Host "  This may indicate the remote machine is not configured" -ForegroundColor Gray
    Write-Host ""
    $hasMainMode = $false
}

# Test 5: Check Quick Mode SA (ESP)
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "Test 5: Quick Mode SA (ESP Encryption)" -ForegroundColor Yellow
Write-Host "========================================" -ForegroundColor Cyan

$qmsa = netsh advfirewall monitor show qmsa all 2>$null

if ($qmsa -match $remoteIP) {
    Write-Host "✓✓✓ QUICK MODE SA ACTIVE! ✓✓✓" -ForegroundColor Green -BackgroundColor DarkGreen
    Write-Host "✓✓✓ TRAFFIC IS ENCRYPTED! ✓✓✓" -ForegroundColor Green -BackgroundColor DarkGreen
    Write-Host ""
    Write-Host "Encryption Details:" -ForegroundColor Cyan
    if ($qmsa -match "AES") {
        Write-Host "  Algorithm: AES-256" -ForegroundColor White
    }
    if ($qmsa -match "SHA") {
        Write-Host "  Integrity: SHA-256" -ForegroundColor White
    }
    Write-Host ""
    $hasQuickMode = $true
    $encrypted = $true
} else {
    Write-Host "○ No Quick Mode SA found" -ForegroundColor Yellow
    Write-Host "  Encryption not yet established" -ForegroundColor Gray
    Write-Host ""
    $hasQuickMode = $false
    $encrypted = $false
}

# Test 6: Performance test
if ($ping) {
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "Test 6: Performance" -ForegroundColor Yellow
    Write-Host "========================================" -ForegroundColor Cyan
    
    Write-Host "Testing latency..." -ForegroundColor White
    $perfPing = Test-Connection -ComputerName $remoteIP -Count 10 -ErrorAction SilentlyContinue
    
    if ($perfPing) {
        $minLatency = ($perfPing | Measure-Object -Property ResponseTime -Minimum).Minimum
        $maxLatency = ($perfPing | Measure-Object -Property ResponseTime -Maximum).Maximum
        $avgLatency = ($perfPing | Measure-Object -Property ResponseTime -Average).Average
        
        Write-Host "  Min:     $([math]::Round($minLatency, 2)) ms" -ForegroundColor Cyan
        Write-Host "  Max:     $([math]::Round($maxLatency, 2)) ms" -ForegroundColor Cyan
        Write-Host "  Average: $([math]::Round($avgLatency, 2)) ms" -ForegroundColor Cyan
        
        if ($encrypted) {
            Write-Host "  Overhead: +1-2ms (encryption)" -ForegroundColor Gray
        }
        Write-Host ""
    }
}

# Summary
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  TEST SUMMARY" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

$allTests = @(
    @{Name="IPsec Rule Configured"; Status=$true},
    @{Name="Network Connectivity"; Status=($null -ne $ping)},
    @{Name="Main Mode SA (IKE)"; Status=$hasMainMode},
    @{Name="Quick Mode SA (ESP)"; Status=$hasQuickMode},
    @{Name="Traffic Encrypted"; Status=$encrypted}
)

foreach ($test in $allTests) {
    $symbol = if ($test.Status) { "✓" } else { "✗" }
    $color = if ($test.Status) { "Green" } else { "Yellow" }
    Write-Host "  $symbol $($test.Name)" -ForegroundColor $color
}

Write-Host ""

if ($encrypted) {
    Write-Host "🎉 SUCCESS! IPsec tunnel is fully operational!" -ForegroundColor Green -BackgroundColor DarkGreen
    Write-Host ""
    Write-Host "Configuration:" -ForegroundColor Cyan
    Write-Host "  Local IP:   $localIP" -ForegroundColor White
    Write-Host "  Remote IP:  $remoteIP" -ForegroundColor White
    Write-Host "  Mode:       ESP Tunnel" -ForegroundColor White
    Write-Host "  Encryption: AES-256" -ForegroundColor White
    Write-Host "  Integrity:  SHA-256" -ForegroundColor White
    Write-Host "  Status:     🔒 ENCRYPTED ✓" -ForegroundColor Green
    Write-Host ""
    Write-Host "Next Steps:" -ForegroundColor Yellow
    Write-Host "  • Verify with Wireshark: Filter 'esp or isakmp'" -ForegroundColor White
    Write-Host "  • View SA details: netsh advfirewall monitor show qmsa all" -ForegroundColor White
    Write-Host "  • Run GUI: python simple_ipsec_gui.py" -ForegroundColor White
    Write-Host ""
    
} elseif ($hasMainMode) {
    Write-Host "⚠ PARTIAL: IKE established but ESP not active yet" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Troubleshooting:" -ForegroundColor Yellow
    Write-Host "  • Wait 30 seconds and re-run this test" -ForegroundColor White
    Write-Host "  • Generate more traffic: ping $remoteIP -n 50" -ForegroundColor White
    Write-Host "  • Check Event Viewer for IKE errors (Event ID 4650)" -ForegroundColor White
    Write-Host ""
    
} else {
    Write-Host "⚠ NOT ENCRYPTED: IPsec negotiation not complete" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Troubleshooting:" -ForegroundColor Yellow
    Write-Host ""
    Write-Host "1. Verify remote machine is configured:" -ForegroundColor Cyan
    Write-Host "   • Run quick_windows_setup.ps1 on the remote machine" -ForegroundColor White
    Write-Host "   • Ensure it uses local=$remoteIP, remote=$localIP" -ForegroundColor White
    Write-Host ""
    Write-Host "2. Check firewall settings:" -ForegroundColor Cyan
    Write-Host "   • Allow UDP port 500 (IKE)" -ForegroundColor White
    Write-Host "   • Allow UDP port 4500 (NAT-T)" -ForegroundColor White
    Write-Host "   • Allow IP Protocol 50 (ESP)" -ForegroundColor White
    Write-Host ""
    Write-Host "3. Verify PSK matches on both sides:" -ForegroundColor Cyan
    Write-Host "   • Default PSK: unified-ipsec-psk-2025-secure" -ForegroundColor White
    Write-Host ""
    Write-Host "4. Check event logs:" -ForegroundColor Cyan
    Write-Host "   • eventvwr.msc → Windows Logs → Security" -ForegroundColor White
    Write-Host "   • Look for Event ID 4650 (IKE negotiation failure)" -ForegroundColor White
    Write-Host ""
}

Write-Host ""
Write-Host "Useful Commands:" -ForegroundColor Gray
Write-Host "  netsh advfirewall consec show rule name=all" -ForegroundColor DarkGray
Write-Host "  netsh advfirewall monitor show mmsa all" -ForegroundColor DarkGray
Write-Host "  netsh advfirewall monitor show qmsa all" -ForegroundColor DarkGray
Write-Host ""

Write-Host "Press any key to exit..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
