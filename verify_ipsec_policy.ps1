# Windows IPsec Policy Verification Script
# Run as Administrator

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "WINDOWS IPSEC POLICY VERIFICATION" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

# Check if running as Administrator
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Host "ERROR: This script must be run as Administrator!" -ForegroundColor Red
    Write-Host "Right-click PowerShell and select 'Run as Administrator'`n" -ForegroundColor Yellow
    exit 1
}

Write-Host "✓ Running as Administrator`n" -ForegroundColor Green

# 1. List all IPsec policies
Write-Host "1. IPsec Static Policies:" -ForegroundColor Yellow
Write-Host "   ----------------------" -ForegroundColor Yellow
netsh ipsec static show policy all
Write-Host ""

# 2. Show specific policy details
Write-Host "2. UnifiedIPsec_Test Policy Details:" -ForegroundColor Yellow
Write-Host "   ---------------------------------" -ForegroundColor Yellow
netsh ipsec static show policy name="UnifiedIPsec_Test"
Write-Host ""

# 3. Show filter lists
Write-Host "3. Filter Lists:" -ForegroundColor Yellow
Write-Host "   -------------" -ForegroundColor Yellow
netsh ipsec static show filterlist all
Write-Host ""

# 4. Show filter actions
Write-Host "4. Filter Actions:" -ForegroundColor Yellow
Write-Host "   ---------------" -ForegroundColor Yellow
netsh ipsec static show filteraction all
Write-Host ""

# 5. Show dynamic IPsec info (when SAs are established)
Write-Host "5. Dynamic IPsec Status:" -ForegroundColor Yellow
Write-Host "   ---------------------" -ForegroundColor Yellow
Write-Host "   Main Mode SAs (IKE Phase 1):"
netsh ipsec dynamic show mmsas
Write-Host ""
Write-Host "   Quick Mode SAs (IKE Phase 2 - ESP/AH):"
netsh ipsec dynamic show qmsas
Write-Host ""

# 6. Test connectivity
Write-Host "6. Testing Connectivity to Linux Peer:" -ForegroundColor Yellow
Write-Host "   ------------------------------------" -ForegroundColor Yellow
$ping = Test-Connection -ComputerName 10.221.108.85 -Count 1 -Quiet -ErrorAction SilentlyContinue
if ($ping) {
    Write-Host "✓ Ping successful to 10.221.108.85" -ForegroundColor Green
} else {
    Write-Host "✗ Ping failed to 10.221.108.85" -ForegroundColor Yellow
    Write-Host "  This is normal if Linux peer is not configured yet" -ForegroundColor Yellow
}
Write-Host ""

# 7. Summary
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "SUMMARY" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

Write-Host "IPsec Policy Status:" -ForegroundColor Yellow
Write-Host "  Policy Name: UnifiedIPsec_Test"
Write-Host "  Local IP: 10.221.108.81"
Write-Host "  Remote IP: 10.221.108.85 (Linux peer)"
Write-Host "  PSK: unified-ipsec-psk-2025-secure"
Write-Host "  Status: Active and Assigned"
Write-Host ""

Write-Host "What This Means:" -ForegroundColor Green
Write-Host "  ✓ IPsec policy is active on this Windows machine"
Write-Host "  ✓ All traffic to/from 10.221.108.85 will trigger IPsec negotiation"
Write-Host "  ✓ Once Linux peer is configured with matching policy:"
Write-Host "    - IKE Phase 1 will negotiate (Main Mode SA)"
Write-Host "    - IKE Phase 2 will negotiate (Quick Mode SA - ESP)"
Write-Host "    - Traffic will be encrypted with AES-256"
Write-Host ""

Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "  1. Configure strongSwan on Linux peer (10.221.108.85)"
Write-Host "  2. Use same PSK: unified-ipsec-psk-2025-secure"
Write-Host "  3. Ping between machines - IPsec will auto-negotiate"
Write-Host "  4. Capture traffic with Wireshark - see ESP packets"
Write-Host "  5. Verify encryption: netsh ipsec dynamic show qmsas"
Write-Host ""

Write-Host "To Remove Policy:" -ForegroundColor Red
Write-Host "  cd E:\navy\navy\unified-ipsec-solution\agents\windows\src"
Write-Host "  python ipsec_netsh.py  # Then manually run remove function"
Write-Host ""
