# Windows-to-Windows IPsec Connection Guide

## 🚀 Quick Start (Easiest Method)

### Method 1: One-Click PowerShell Script

This is the **easiest and fastest** way to set up IPsec between two Windows PCs.

#### On BOTH Machines:

1. **Open PowerShell as Administrator**
   - Press `Win + X`
   - Select "Windows PowerShell (Admin)" or "Terminal (Admin)"

2. **Navigate to the project directory**
   ```powershell
   cd e:\navy\navy\unified-ipsec-solution
   ```

3. **Run the quick setup script**
   ```powershell
   .\quick_windows_setup.ps1
   ```

4. **Follow the prompts:**
   - The script will auto-detect your IP address
   - Enter the IP address of the OTHER machine
   - Confirm to proceed

5. **Done!** The script will:
   - Create the IPsec tunnel rule
   - Test connectivity
   - Generate traffic to establish Security Associations
   - Show you the status

**Example:**
```
Machine A (10.221.108.81):
  Your IP:   10.221.108.81  (auto-detected)
  Remote IP: 10.221.108.1   (you enter this)

Machine B (10.221.108.1):
  Your IP:   10.221.108.1   (auto-detected)  
  Remote IP: 10.221.108.81  (you enter this)
```

---

## 🖥️ Method 2: GUI Application

If you prefer a graphical interface:

1. **Open PowerShell as Administrator**

2. **Navigate to the agent directory**
   ```powershell
   cd e:\navy\navy\unified-ipsec-solution\agents\windows\src
   ```

3. **Run the GUI application**
   ```powershell
   python simple_ipsec_gui.py
   ```

4. **In the GUI:**
   - Enter your IP address (or click "Detect")
   - Enter the remote machine's IP address
   - Keep the default PSK or change it (must match on both sides)
   - Click **"Connect"**

5. **Repeat on the other machine** with IPs swapped

6. **Click "Check Status"** to verify encryption is active

---

## 🛠️ Method 3: Python API (For Developers)

Use the Python API directly for automation or integration:

```python
from windows_ipsec_native import WindowsNativeIPsec, quick_setup_windows_to_windows

# Quick setup
success, manager = quick_setup_windows_to_windows(
    local_ip="10.221.108.81",
    remote_ip="10.221.108.1",
    psk="unified-ipsec-psk-2025-secure"
)

if success:
    print("✓ Tunnel established!")
    
    # Check status
    status = manager.get_tunnel_status("UnifiedIPsec_to_10_221_108_1")
    if status and status.get('encrypted'):
        print("✓✓✓ Traffic is encrypted!")
```

---

## 📋 Requirements

- **Operating System:** Windows 10/11 or Windows Server 2016+
- **Privileges:** Administrator rights (required for IPsec configuration)
- **Network:** Both machines must be on the same network or routable to each other
- **Firewall:** Ensure UDP ports 500 (IKE) and 4500 (NAT-T) are allowed
- **Python (for GUI/API):** Python 3.8+ (only needed for GUI or Python methods)

---

## 🔍 Verification & Testing

### Check if Tunnel is Encrypted

After setting up on BOTH machines, run this command:

```powershell
netsh advfirewall monitor show qmsa all
```

**What to look for:**
- You should see entries showing the remote IP
- Look for "ESP" entries indicating encrypted traffic
- If you see this, **traffic is encrypted!** ✅

### Check Main Mode SA (IKE)

```powershell
netsh advfirewall monitor show mmsa all
```

This shows the IKE (Internet Key Exchange) phase 1 negotiation.

### View All IPsec Rules

```powershell
netsh advfirewall consec show rule name=all
```

### Test Connectivity

```powershell
ping <remote-ip> -t
```

Leave this running while checking the Security Associations above.

---

## 📊 Capture with Wireshark

To **visually verify** that traffic is encrypted:

1. **Install Wireshark** (if not already installed)

2. **Run Wireshark as Administrator**

3. **Start capture** on your network interface

4. **Set filter:**
   ```
   esp or isakmp or udp.port==500
   ```

5. **Generate traffic:** 
   ```powershell
   ping <remote-ip> -t
   ```

6. **What you'll see:**
   - **ISAKMP packets** (UDP port 500): IKE negotiation
   - **ESP packets** (Protocol 50): Encrypted data
   - The ping payloads will be **encrypted** inside ESP packets

7. **Save capture** as `windows_ipsec.pcap` for documentation

---

## 🔧 Troubleshooting

### Issue: "Not running as Administrator"
**Solution:** Right-click PowerShell → "Run as administrator"

### Issue: "Remote machine not reachable"
**Solutions:**
- Verify both machines are on same network: `ping <remote-ip>`
- Check firewall settings allow ICMP
- Ensure Windows Firewall allows IPsec (UDP 500, 4500, ESP protocol 50)

### Issue: "Rule created but no encryption (no Quick Mode SA)"
**Solutions:**
- Ensure BOTH machines have the rule configured
- The IPs must be **swapped** (Machine A → Machine B, Machine B → Machine A)
- The PSK must be **identical** on both sides
- Generate traffic between machines: `ping <remote-ip>`
- Wait 10-30 seconds for IKE negotiation

### Issue: "Main Mode SA exists but no Quick Mode SA"
**Solutions:**
- IKE negotiated but ESP not established
- Try generating more traffic: `ping <remote-ip> -n 50`
- Check Windows Event Viewer → Security logs for IKE errors
- Event ID 4650 indicates IKE negotiation failure

### Issue: "Access Denied"
**Solutions:**
- Must run as Administrator
- Some antivirus software may block IPsec configuration
- Temporarily disable third-party security software

---

## 📁 File Reference

| File | Purpose |
|------|---------|
| `quick_windows_setup.ps1` | **Easiest** - One-click PowerShell setup |
| `agents/windows/src/simple_ipsec_gui.py` | GUI application for Windows |
| `agents/windows/src/windows_ipsec_native.py` | Python API for IPsec management |
| `setup_windows_to_windows.ps1` | Original manual setup script |
| `test_windows_to_windows.ps1` | Test and verify existing tunnel |

---

## 🎯 What Gets Created

When you run the setup, this IPsec rule is created:

```
Rule Name:    UnifiedIPsec_to_<remote-ip>
Mode:         Tunnel
Protocol:     ESP (Encapsulating Security Payload)
Encryption:   AES-256
Integrity:    SHA-256
DH Group:     14 (2048-bit)
Auth:         Pre-Shared Key (PSK)
Action:       Require inbound & outbound security
```

This creates a **true IPsec tunnel** with:
- ✅ **Strong encryption** (AES-256)
- ✅ **Data integrity** (SHA-256)
- ✅ **Mutual authentication** (PSK)
- ✅ **Perfect Forward Secrecy** (DH Group 14)

---

## 🎓 For Hackathon/Demo

### Quick Demo Flow:

1. **Show both machines side-by-side**

2. **Run quick setup on Machine A:**
   ```powershell
   .\quick_windows_setup.ps1
   ```

3. **Run quick setup on Machine B:**
   ```powershell
   .\quick_windows_setup.ps1
   ```

4. **Show encryption status:**
   ```powershell
   netsh advfirewall monitor show qmsa all
   ```

5. **Open Wireshark capture** showing ESP packets

6. **Explain:**
   - "All traffic between these Windows machines is now encrypted"
   - "Using industry-standard AES-256 encryption"
   - "Built on native Windows IPsec - no third-party software needed"
   - "Can be centrally managed through our unified platform"

---

## 🔐 Security Notes

- **PSK Security:** The default PSK is for demonstration. In production, use a strong, unique key.
- **Change PSK:** Modify the `psk` parameter in scripts or GUI
- **Key Management:** For production, consider certificate-based authentication instead of PSK
- **Network Segmentation:** IPsec provides encryption but not network isolation
- **Monitoring:** Enable logging for security auditing

---

## 🚀 Advanced Usage

### Remove a Tunnel

```powershell
netsh advfirewall consec delete rule name="UnifiedIPsec_to_10_221_108_1"
```

### Remove All IPsec Rules

```powershell
netsh advfirewall consec delete rule all
```

### Different Encryption Algorithms

Modify the `qmsecmethods` parameter:

```powershell
# AES-128 with SHA-256
qmsecmethods=ESP:SHA256-AES128

# AES-256 with SHA-512
qmsecmethods=ESP:SHA512-AES256

# AES-GCM (combined encryption+auth)
qmsecmethods=ESP:GCMAES256
```

### Custom PSK

```powershell
auth1psk="your-custom-secure-key-here"
```

---

## 📞 Support

If you encounter issues:

1. Check this README's troubleshooting section
2. View Windows Event Viewer → Security logs
3. Run diagnostics: `.\test_windows_to_windows.ps1`
4. Check Windows Firewall settings
5. Verify Administrator privileges

---

## ✅ Success Checklist

- [ ] PowerShell running as Administrator
- [ ] Script executed on BOTH machines
- [ ] IP addresses correctly entered (swapped on each side)
- [ ] Both machines can ping each other
- [ ] Main Mode SA visible (`netsh advfirewall monitor show mmsa all`)
- [ ] Quick Mode SA visible (`netsh advfirewall monitor show qmsa all`)
- [ ] ESP packets visible in Wireshark
- [ ] ✅ **Traffic is encrypted!**

---

**Made with ❤️ for Naval Innovation 2025 by Team Shadow Bytes**
