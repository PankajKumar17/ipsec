#!/usr/bin/env python3
"""
Setup IPsec Tunnel Using Native Windows Implementation
No strongSwan required - uses custom Windows agents
"""

import requests
import json
import sys
import argparse

# Configuration
CENTRAL_SERVER = "http://192.168.223.95:8443"
DEVICE_1_IP = "192.168.223.95"
DEVICE_2_IP = "192.168.223.126"
PSK = "test-shared-secret-123"

def register_devices():
    """Register both devices with the central server"""
    print("Step 1: Registering devices with central server...")
    
    devices = [
        {
            "name": "Device-1-Native",
            "hostname": "device1-win",
            "ip_address": DEVICE_1_IP,
            "os_type": "windows",
            "description": "Windows device with native IPsec agent"
        },
        {
            "name": "Device-2-Native",
            "hostname": "device2-win", 
            "ip_address": DEVICE_2_IP,
            "os_type": "windows",
            "description": "Windows device with native IPsec agent"
        }
    ]
    
    registered_devices = []
    
    for device_data in devices:
        try:
            response = requests.post(
                f"{CENTRAL_SERVER}/api/v1/devices",
                json=device_data,
                headers={"Content-Type": "application/json"}
            )
            
            if response.status_code in [200, 201]:
                result = response.json()
                print(f"✓ Registered {device_data['name']}: {result['device']['id']}")
                registered_devices.append(result['device'])
            else:
                print(f"✗ Failed to register {device_data['name']}: {response.text}")
        except Exception as e:
            print(f"✗ Error registering {device_data['name']}: {e}")
    
    return registered_devices


def create_tunnel(device1, device2):
    """Create IPsec tunnel between devices"""
    print("\nStep 2: Creating tunnel in database...")
    
    tunnel_data = {
        "name": f"Native-Tunnel-{device1['name']}-to-{device2['name']}",
        "device_id": device1['id'],
        "local_address": device1['ip_address'],
        "remote_gateway": device2['ip_address'],
        "local_subnet": f"{device1['ip_address']}/32",
        "remote_subnet": f"{device2['ip_address']}/32",
        "mode": "ESP_TUNNEL",
        "encryption_algorithm": "aes256gcm",
        "integrity_algorithm": "sha256",
        "dh_group": 19,
        "auto_start": True,
        "config": {
            "psk": PSK,
            "local_port": 5500,
            "remote_port": 5500,
            "ike_lifetime": 86400,
            "esp_lifetime": 3600
        }
    }
    
    try:
        response = requests.post(
            f"{CENTRAL_SERVER}/api/v1/tunnels",
            json=tunnel_data,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code in [200, 201]:
            result = response.json()
            print(f"✓ Tunnel created: {result['tunnel']['id']}")
            return result['tunnel']
        else:
            print(f"✗ Failed to create tunnel: {response.text}")
            return None
    except Exception as e:
        print(f"✗ Error creating tunnel: {e}")
        return None


def print_agent_config(device1, device2, tunnel):
    """Print agent configuration for both devices"""
    print("\n" + "="*80)
    print("NATIVE WINDOWS AGENT CONFIGURATION")
    print("="*80)
    
    print(f"\n### Device 1 ({device1['ip_address']}) - Configuration ###\n")
    print("Run this command in PowerShell as Administrator:")
    print("-" * 80)
    print(f"""
cd e:\\navy\\navy\\unified-ipsec-solution\\agents\\windows\\src
python test_create_tunnel.py

# Or with custom peer:
# Edit test_create_tunnel.py and change PEER_ADDRESS to "{device2['ip_address']}"
""")
    
    print(f"\n### Device 2 ({device2['ip_address']}) - Configuration ###\n")
    print("Run this command in PowerShell as Administrator:")
    print("-" * 80)
    print(f"""
cd <path-to-project>\\agents\\windows\\src
python test_create_tunnel.py

# Or with custom peer:
# Edit test_create_tunnel.py and change PEER_ADDRESS to "{device1['ip_address']}"
""")


def print_next_steps():
    """Print next steps"""
    print("\n" + "="*80)
    print("NEXT STEPS")
    print("="*80)
    print(f"""
1. **On Device 1 ({DEVICE_1_IP}):**
   
   a. Open PowerShell as Administrator
   
   b. Navigate to project:
      cd e:\\navy\\navy\\unified-ipsec-solution
   
   c. Run the agent:
      python agents\\windows\\src\\test_create_tunnel.py
   
   d. The agent will:
      • Initialize WFP (Windows Filtering Platform)
      • Create virtual network adapter (Wintun)
      • Establish IPsec tunnel to {DEVICE_2_IP}
      • Start forwarding encrypted packets

2. **On Device 2 ({DEVICE_2_IP}):**
   
   a. Copy the entire project folder to Device 2
   
   b. Open PowerShell as Administrator
   
   c. Edit the peer address:
      • Open: agents\\windows\\src\\test_create_tunnel.py
      • Change PEER_ADDRESS = "{DEVICE_1_IP}"
   
   d. Run the agent:
      python agents\\windows\\src\\test_create_tunnel.py

3. **Monitor on Central Server:**
   
   • Dashboard: {CENTRAL_SERVER}
   • The agents can report statistics to the central server
   • View tunnel status in real-time

4. **Test Traffic:**
   
   • Ping between devices
   • Send HTTP requests
   • Transfer files
   • All traffic will be encrypted with ESP

5. **Check Status:**
   
   The agent shows real-time statistics:
   • Packets sent/received
   • Bytes transferred
   • Connection status
   • Virtual IP addresses

═══════════════════════════════════════════════════════════════════════════════

ADVANTAGES OF NATIVE IMPLEMENTATION:

✓ No strongSwan installation required
✓ Native Windows integration (WFP)
✓ High-performance Wintun virtual adapter
✓ Direct integration with central management
✓ Real-time statistics reporting
✓ Automatic policy management
✓ Support for all Windows versions

═══════════════════════════════════════════════════════════════════════════════

PRE-REQUISITES:

1. Administrator privileges on both devices
2. Python 3.7+ installed
3. wintun.dll in agents/windows/ folder
4. Windows Filtering Platform enabled
5. No firewall blocking UDP 5500

═══════════════════════════════════════════════════════════════════════════════

TROUBLESHOOTING:

• "Failed to initialize WFP" → Run as Administrator
• "Wintun not found" → Download wintun.dll from https://www.wintun.net/
• "No packets received" → Check Windows Firewall allows UDP 5500
• "Tunnel not showing in dashboard" → Agents need to report stats via API

═══════════════════════════════════════════════════════════════════════════════
""")


def main():
    parser = argparse.ArgumentParser(description="Setup native Windows IPsec tunnel")
    parser.add_argument("--skip-registration", action="store_true", 
                       help="Skip device registration (if already registered)")
    args = parser.parse_args()
    
    print("Native Windows IPsec Tunnel Setup")
    print("="*80)
    print("✓ Using custom Windows agent (no strongSwan required)")
    print("="*80)
    
    if not args.skip_registration:
        # Register devices
        devices = register_devices()
        
        if len(devices) < 2:
            print("\n✗ Failed to register devices. Please check the central server.")
            sys.exit(1)
        
        device1, device2 = devices[0], devices[1]
        
        # Create tunnel
        tunnel = create_tunnel(device1, device2)
        
        if not tunnel:
            print("\n✗ Failed to create tunnel.")
            sys.exit(1)
        
        # Print configurations
        print_agent_config(device1, device2, tunnel)
    
    # Print next steps
    print_next_steps()
    
    print("\n✓ Setup complete!")
    print("✓ Ready to run native Windows agents on both devices")


if __name__ == "__main__":
    main()
