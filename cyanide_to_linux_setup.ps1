# CYANIDE902 to Linux IPsec Setup
# Run on CYANIDE902 (10.221.108.1) as Administrator

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "CYANIDE902 to LINUX IPSEC TUNNEL" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

Write-Host "Creating IPsec tunnel from CYANIDE902 to Linux..." -ForegroundColor Yellow
Write-Host "  Local: 10.221.108.1 (CYANIDE902)"
Write-Host "  Remote: 10.221.108.85 (Linux)"
Write-Host ""

# Create IPsec rule on CYANIDE902 for Linux
netsh advfirewall consec add rule name="UnifiedIPsec_to_Linux" `
    mode=tunnel `
    endpoint1=10.221.108.1/32 `
    endpoint2=10.221.108.85/32 `
    localtunnelendpoint=10.221.108.1 `
    remotetunnelendpoint=10.221.108.85 `
    action=requireinrequireout `
    auth1=computerpsk `
    auth1psk="unified-ipsec-psk-2025-secure" `
    qmsecmethods=ESP:SHA256-AES256 `
    qmpfs=dhgroup14

if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ IPsec rule created!" -ForegroundColor Green
} else {
    Write-Host "✗ Failed to create rule" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "Verifying rules on CYANIDE902..." -ForegroundColor Yellow
netsh advfirewall consec show rule name=all

Write-Host ""
Write-Host "Testing connectivity..." -ForegroundColor Yellow
ping 10.221.108.85 -n 4

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "NEXT: CONFIGURE LINUX" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "On Linux (10.221.108.85), run:" -ForegroundColor Yellow
Write-Host ""
Write-Host 'sudo tee /etc/ipsec.conf > /dev/null <<EOF' -ForegroundColor Cyan
Write-Host 'config setup' -ForegroundColor Gray
Write-Host '    uniqueids=yes' -ForegroundColor Gray
Write-Host '' -ForegroundColor Gray
Write-Host 'conn cyanide-to-linux' -ForegroundColor Gray
Write-Host '    type=tunnel' -ForegroundColor Gray
Write-Host '    left=10.221.108.85' -ForegroundColor Gray
Write-Host '    leftsubnet=10.221.108.85/32' -ForegroundColor Gray
Write-Host '    right=10.221.108.1' -ForegroundColor Gray
Write-Host '    rightsubnet=10.221.108.1/32' -ForegroundColor Gray
Write-Host '    keyexchange=ikev2' -ForegroundColor Gray
Write-Host '    ike=aes256-sha256-modp2048!' -ForegroundColor Gray
Write-Host '    esp=aes256-sha256!' -ForegroundColor Gray
Write-Host '    authby=secret' -ForegroundColor Gray
Write-Host '    auto=route' -ForegroundColor Gray
Write-Host '    dpdaction=restart' -ForegroundColor Gray
Write-Host 'EOF' -ForegroundColor Cyan
Write-Host ''
Write-Host "echo '10.221.108.85 10.221.108.1 : PSK ""unified-ipsec-psk-2025-secure""' | sudo tee /etc/ipsec.secrets" -ForegroundColor Cyan
Write-Host 'sudo chmod 600 /etc/ipsec.secrets' -ForegroundColor Cyan
Write-Host 'sudo ipsec restart' -ForegroundColor Cyan
Write-Host 'sudo ipsec statusall' -ForegroundColor Cyan
Write-Host ""
