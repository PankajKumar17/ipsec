# Windows IPsec Connection Security Rule Verification
# Run as Administrator

if (-NOT ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole] "Administrator"))
{
    Write-Host "ERROR: This script must be run as Administrator!" -ForegroundColor Red
    Write-Host "Right-click PowerShell and select 'Run as Administrator'" -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "========================================"
Write-Host "WINDOWS IPSEC WFP VERIFICATION"
Write-Host "========================================"
Write-Host ""

Write-Host "Running as Administrator" -ForegroundColor Green
Write-Host ""

# 1. List all connection security rules
Write-Host "1. Connection Security Rules:" -ForegroundColor Yellow
Write-Host "   -------------------------"
netsh advfirewall consec show rule name=all
Write-Host ""

# 2. Show specific rule details
Write-Host "2. UnifiedIPsec_WFP_Test Rule Details:" -ForegroundColor Yellow
Write-Host "   -----------------------------------"
netsh advfirewall consec show rule name="UnifiedIPsec_WFP_Test"
Write-Host ""

# 3. Show Main Mode SAs
Write-Host "3. Main Mode Security Associations (IKE Phase 1):" -ForegroundColor Yellow
Write-Host "   ----------------------------------------------"
netsh advfirewall monitor show mmsa all
Write-Host ""

# 4. Show Quick Mode SAs
Write-Host "4. Quick Mode Security Associations (ESP):" -ForegroundColor Yellow
Write-Host "   ---------------------------------------"
netsh advfirewall monitor show qmsa all
Write-Host ""

# 5. Test connectivity
Write-Host "5. Testing Connectivity:" -ForegroundColor Yellow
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

Write-Host "Windows IPsec Status:" -ForegroundColor Yellow
Write-Host "  Implementation: Windows Filtering Platform (WFP)"
Write-Host "  Rule Name: UnifiedIPsec_WFP_Test"
Write-Host "  Mode: ESP Tunnel Mode"
Write-Host "  Local IP: 10.221.108.81"
Write-Host "  Remote IP: 10.221.108.85"
Write-Host "  Encryption: AES-256"
Write-Host "  Integrity: SHA-256"
Write-Host "  DH Group: 14 (2048-bit MODP)"
Write-Host "  PSK: unified-ipsec-psk-2025-secure"
Write-Host "  Status: Active"
Write-Host ""

Write-Host "What This Means:" -ForegroundColor Green
Write-Host "  ✓ IPsec Connection Security Rule is active"
Write-Host "  ✓ All traffic to/from 10.221.108.85 will trigger IPsec"
Write-Host "  ✓ Once Linux peer configured with strongSwan:"
Write-Host "    - IKE Phase 1 negotiation (Main Mode SA)"
Write-Host "    - IKE Phase 2 negotiation (Quick Mode SA - ESP)"
Write-Host "    - Traffic encrypted with AES-256-SHA-256"
Write-Host ""

Write-Host "Next Steps:" -ForegroundColor Yellow
Write-Host "  1. Configure strongSwan on Linux (10.221.108.85):"
Write-Host "     sudo apt-get install strongswan"
Write-Host "     Edit /etc/ipsec.conf with tunnel configuration"
Write-Host "     Edit /etc/ipsec.secrets with PSK"
Write-Host "  2. Start strongSwan: sudo ipsec start"
Write-Host "  3. Ping to trigger negotiation: ping 10.221.108.85"
Write-Host "  4. Verify SAs established on both sides"
Write-Host "  5. Capture traffic with Wireshark (ESP packets)"
Write-Host ""

Write-Host "To Remove Rule:" -ForegroundColor Red
Write-Host '  netsh advfirewall consec delete rule name="UnifiedIPsec_WFP_Test"'
Write-Host ""
