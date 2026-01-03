# Allow IKE/IPsec traffic from Ubuntu
# Run as Administrator

Write-Host "Adding Windows Firewall rules for IPsec..." -ForegroundColor Cyan

# Allow IKE (UDP 500)
netsh advfirewall firewall add rule name="Allow IKE from Ubuntu" dir=in action=allow protocol=UDP localport=500 remoteip=192.168.137.108
Write-Host "✓ IKE (UDP 500) allowed" -ForegroundColor Green

# Allow NAT-T (UDP 4500)
netsh advfirewall firewall add rule name="Allow NAT-T from Ubuntu" dir=in action=allow protocol=UDP localport=4500 remoteip=192.168.137.108
Write-Host "✓ NAT-T (UDP 4500) allowed" -ForegroundColor Green

# Allow ESP (Protocol 50)
netsh advfirewall firewall add rule name="Allow ESP from Ubuntu" dir=in action=allow protocol=50 remoteip=192.168.137.108
Write-Host "✓ ESP (Protocol 50) allowed" -ForegroundColor Green

Write-Host ""
Write-Host "Windows Firewall configured!" -ForegroundColor Green
Write-Host "Now initiate from Ubuntu with: sudo swanctl --initiate --child win-ikev2" -ForegroundColor Yellow
