# Linux strongSwan Troubleshooting Commands
# Run each section and share the output

echo "=========================================="
echo "STEP 1: Check strongSwan Status"
echo "=========================================="
sudo ipsec status
sudo systemctl status strongswan-starter 2>/dev/null || sudo service ipsec status

echo ""
echo "=========================================="
echo "STEP 2: Check IPsec Policies (might be blocking)"
echo "=========================================="
sudo ip xfrm policy show
sudo ip xfrm state show

echo ""
echo "=========================================="
echo "STEP 3: Stop Everything and Clear"
echo "=========================================="
sudo ipsec stop
sudo systemctl stop strongswan-starter 2>/dev/null
sudo ip xfrm policy flush
sudo ip xfrm state flush

echo ""
echo "=========================================="
echo "STEP 4: Test Connectivity Now"
echo "=========================================="
echo "Testing ping to Windows..."
ping -c 4 10.221.108.81

echo ""
echo "Testing HTTP to central management..."
curl -v http://10.221.108.81:8443/ 2>&1 | head -20

echo ""
echo "Testing with wget..."
wget --timeout=5 --tries=1 http://10.221.108.81:8443/ -O - 2>&1 | head -10

echo ""
echo "=========================================="
echo "STEP 5: Check Routing"
echo "=========================================="
ip route get 10.221.108.81

echo ""
echo "=========================================="
echo "STEP 6: Check Firewall"
echo "=========================================="
sudo iptables -L -n | grep -E "10.221.108|8443"

echo ""
echo "=========================================="
echo "STEP 7: Check if strongSwan created any rules"
echo "=========================================="
sudo iptables -L -n -v | grep -A5 -B5 "esp\|ah\|500\|4500"

echo ""
echo "=========================================="
echo "If HTTP still doesn't work, strongSwan may have"
echo "added persistent iptables rules or xfrm policies"
echo "=========================================="
