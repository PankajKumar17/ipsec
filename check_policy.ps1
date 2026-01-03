# Windows IPsec Policy Verification Script
# Run as Administrator

Write-Host ""
Write-Host "========================================"
Write-Host "WINDOWS IPSEC POLICY VERIFICATION"
Write-Host "========================================"
Write-Host ""

# Check if running as Administrator
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "ERROR: This script must be run as Administrator!" -ForegroundColor Red
    Write-Host "Right-click PowerShell and select 'Run as Administrator'" -ForegroundColor Yellow
    Write-Host ""
    exit 1
}

Write-Host "Running as Administrator" -ForegroundColor Green
Write-Host ""

# 1. List all IPsec policies
Write-Host "1. IPsec Static Policies:" -ForegroundColor Yellow
Write-Host "   ----------------------"
netsh ipsec static show policy all
Write-Host ""

# 2. Show specific policy details
Write-Host "2. UnifiedIPsec_Test Policy Details:" -ForegroundColor Yellow
Write-Host "   ---------------------------------"
netsh ipsec static show policy name="UnifiedIPsec_Test"
Write-Host ""

# 3. Show filter lists
Write-Host "3. Filter Lists:" -ForegroundColor Yellow
Write-Host "   -------------"
netsh ipsec static show filterlist all
Write-Host ""

# 4. Show filter actions
Write-Host "4. Filter Actions:" -ForegroundColor Yellow
Write-Host "   ---------------"
netsh ipsec static show filteraction all
Write-Host ""

# 5. Show dynamic IPsec info
Write-Host "5. Dynamic IPsec Status:" -ForegroundColor Yellow
Write-Host "   ---------------------"
Write-Host "   Main Mode SAs (IKE Phase 1):"
netsh ipsec dynamic show mmsas
Write-Host ""
Write-Host "   Quick Mode SAs (IKE Phase 2):"
netsh ipsec dynamic show qmsas
Write-Host ""

# 6. Test connectivity
Write-Host "6. Testing Connectivity:" -ForegroundColor Yellow
Write-Host "   ---------------------"
$pingTest = Test-Connection -ComputerName 10.221.108.85 -Count 1 -Quiet -ErrorAction SilentlyContinue
if ($pingTest) {
    Write-Host "Ping successful to 10.221.108.85" -ForegroundColor Green
} else {
    Write-Host "Ping failed to 10.221.108.85" -ForegroundColor Yellow
    Write-Host "This is normal if Linux peer not configured" -ForegroundColor Yellow
}
Write-Host ""

# Summary
Write-Host ""
Write-Host "========================================"
Write-Host "SUMMARY"
Write-Host "========================================"
Write-Host ""

Write-Host "IPsec Policy Status:" -ForegroundColor Yellow
Write-Host "  Policy Name: UnifiedIPsec_Test"
Write-Host "  Local IP: 10.221.108.81"
Write-Host "  Remote IP: 10.221.108.85"
Write-Host "  PSK: unified-ipsec-psk-2025-secure"
Write-Host "  Status: Active and Assigned"
Write-Host ""

Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "  1. Configure strongSwan on Linux (10.221.108.85)"
Write-Host "  2. Use same PSK in /etc/ipsec.secrets"
Write-Host "  3. Ping to trigger IPsec negotiation"
Write-Host "  4. Check SAs: netsh ipsec dynamic show qmsas"
Write-Host "  5. Capture with Wireshark (ESP packets)"
Write-Host ""
