# Quick Wireshark Capture Guide for IPsec Verification

## Wireshark Setup

1. **Download Wireshark** (if not installed):
   https://www.wireshark.org/download.html

2. **Run Wireshark as Administrator**
   - Right-click Wireshark → Run as Administrator

3. **Start Capture:**
   - Select your network interface (Wi-Fi or Ethernet)
   - Click the blue shark fin to start capture

4. **Apply Filter:**
   Click in the filter bar and enter:
   ```
   esp or isakmp or udp.port==500 or udp.port==4500 or (ip.src==10.221.108.1 and ip.dst==10.221.108.81) or (ip.src==10.221.108.81 and ip.dst==10.221.108.1)
   ```

5. **Generate Traffic:**
   In PowerShell:
   ```powershell
   ping 10.221.108.1 -n 20
   ```

6. **What You Should See:**

   **ISAKMP Packets (UDP 500):**
   - Source: 10.221.108.81
   - Destination: 10.221.108.1
   - Protocol: ISAKMP (Internet Security Association and Key Management Protocol)
   - Info: Identity Protection (Main Mode) or Quick Mode

   **ESP Packets (Protocol 50):**
   - Source: 10.221.108.81
   - Destination: 10.221.108.1
   - Protocol: ESP (Encapsulating Security Payload)
   - Info: ESP (SPI=0x...)
   - **This proves encryption!**

7. **Verify Encryption:**
   - Click on an ESP packet
   - Expand "Encapsulating Security Payload"
   - You'll see "Encrypted Data" field
   - The payload is NOT readable (proves it's encrypted)

8. **Save Capture:**
   - File → Save As
   - Filename: `windows_ipsec_tunnel_proof.pcap`
   - Save to: E:\navy\navy\unified-ipsec-solution\

## What Each Packet Means:

### ISAKMP Phase 1 (Main Mode):
- **Packet 1-2:** Initiator/Responder exchange (negotiate crypto)
- **Packet 3-4:** Key exchange (DH Group 2 or 14)
- **Packet 5-6:** Identity/Authentication (PSK verification)

### ISAKMP Phase 2 (Quick Mode):
- **Packet 7-9:** ESP SA negotiation (AES-256, SHA-256)

### ESP Traffic:
- **All subsequent packets:** Encrypted ICMP (ping) inside ESP
- Protocol 50 in IP header
- SPI (Security Parameter Index) identifies the SA
- Encrypted payload (cannot see original ICMP)

## Evidence for Hackathon:

**Screenshots to capture:**
1. Wireshark showing ESP packets
2. netsh advfirewall monitor show qmsa all
3. netsh advfirewall monitor show mmsa all
4. Ping results (successful with latency)

**Files to save:**
- windows_ipsec_tunnel_proof.pcap
- Screenshots of SAs

## Advanced: Decrypt in Wireshark (Optional)

If you want to see decrypted traffic in Wireshark:
1. Edit → Preferences → Protocols → ESP
2. Check "Attempt to detect/decode encrypted ESP payloads"
3. Add ESP SA parameters (requires SPI, encryption key, auth key)
4. However, **encrypted view proves IPsec is working!**

## Quick Commands Reference:

```powershell
# Continuous ping during capture
ping 10.221.108.1 -t

# Check SAs
netsh advfirewall monitor show qmsa all
netsh advfirewall monitor show mmsa all

# View all rules
netsh advfirewall consec show rule name=all

# Test other traffic
Test-NetConnection -ComputerName 10.221.108.1 -Port 445
Test-NetConnection -ComputerName 10.221.108.1 -Port 3389
```

---

**This capture proves your IPsec implementation works and encrypts traffic!**
