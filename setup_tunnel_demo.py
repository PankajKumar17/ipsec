#!/usr/bin/env python3
"""
Setup IPsec Tunnel Demo
Establishes tunnels between two devices for demonstration
"""

import requests
import json
import sys

# Configuration
CENTRAL_SERVER = "http://192.168.223.95:8443"
DEVICE_1_IP = "192.168.223.95"
DEVICE_2_IP = "192.168.223.126"

def register_devices():
    """Register both devices with the central server"""
    print("Step 1: Registering devices...")
    
    devices = [
        {
            "name": "Device-1-Gateway",
            "hostname": "device1",
            "ip_address": DEVICE_1_IP,
            "os_type": "windows",
            "description": "Primary gateway device"
        },
        {
            "name": "Device-2-Client",
            "hostname": "device2", 
            "ip_address": DEVICE_2_IP,
            "os_type": "windows",
            "description": "Secondary client device"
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
    print("\nStep 2: Creating IPsec tunnel...")
    
    tunnel_data = {
        "name": f"Tunnel-{device1['name']}-to-{device2['name']}",
        "device_id": device1['id'],
        "local_address": device1['ip_address'],
        "remote_gateway": device2['ip_address'],
        "local_subnet": "192.168.223.95/32",
        "remote_subnet": "192.168.223.126/32",
        "mode": "ESP_TUNNEL",
        "encryption_algorithm": "aes256",
        "integrity_algorithm": "sha256",
        "dh_group": 14,
        "auto_start": True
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


def generate_certificates(device):
    """Generate certificate for device"""
    print(f"\nStep 3: Generating certificate for {device['name']}...")
    
    cert_data = {
        "device_id": device['id'],
        "common_name": device['hostname'],
        "validity_days": 365
    }
    
    try:
        response = requests.post(
            f"{CENTRAL_SERVER}/api/v1/certificates/generate",
            json=cert_data,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code in [200, 201]:
            print(f"✓ Certificate generated for {device['name']}")
            return True
        else:
            print(f"✗ Failed to generate certificate: {response.text}")
            return False
    except Exception as e:
        print(f"✗ Error generating certificate: {e}")
        return False


def print_strongswan_config(device1, device2, tunnel):
    """Print strongSwan configuration for both devices"""
    print("\n" + "="*80)
    print("STRONGSWAN CONFIGURATION")
    print("="*80)
    
    # Device 1 Configuration
    print(f"\n### Configuration for Device 1 ({device1['ip_address']}) ###")
    print("\nFile: /etc/ipsec.conf (or C:\\Program Files\\strongSwan\\etc\\ipsec.conf)")
    print("-" * 80)
    print(f"""
config setup
    charondebug="ike 2, knl 2, cfg 2, net 2"
    uniqueids=no

conn {tunnel['name']}
    auto=start
    type=tunnel
    keyexchange=ikev2
    
    # Local (Device 1)
    left={device1['ip_address']}
    leftsubnet={device1['ip_address']}/32
    leftid={device1['hostname']}
    leftauth=psk
    
    # Remote (Device 2)  
    right={device2['ip_address']}
    rightsubnet={device2['ip_address']}/32
    rightid={device2['hostname']}
    rightauth=psk
    
    # Phase 1 (IKE)
    ike=aes256-sha256-modp2048!
    
    # Phase 2 (ESP)
    esp=aes256-sha256!
    
    # Lifetime
    ikelifetime=24h
    lifetime=8h
    
    # DPD
    dpdaction=restart
    dpddelay=30s
""")
    
    print("\nFile: /etc/ipsec.secrets (or C:\\Program Files\\strongSwan\\etc\\ipsec.secrets)")
    print("-" * 80)
    print(f"{device1['hostname']} {device2['hostname']} : PSK \"ChangeThisStrongPreSharedKey123!@#\"")
    
    # Device 2 Configuration
    print(f"\n\n### Configuration for Device 2 ({device2['ip_address']}) ###")
    print("\nFile: /etc/ipsec.conf (or C:\\Program Files\\strongSwan\\etc\\ipsec.conf)")
    print("-" * 80)
    print(f"""
config setup
    charondebug="ike 2, knl 2, cfg 2, net 2"
    uniqueids=no

conn {tunnel['name']}
    auto=start
    type=tunnel
    keyexchange=ikev2
    
    # Local (Device 2)
    left={device2['ip_address']}
    leftsubnet={device2['ip_address']}/32
    leftid={device2['hostname']}
    leftauth=psk
    
    # Remote (Device 1)
    right={device1['ip_address']}
    rightsubnet={device1['ip_address']}/32
    rightid={device1['hostname']}
    rightauth=psk
    
    # Phase 1 (IKE)
    ike=aes256-sha256-modp2048!
    
    # Phase 2 (ESP)
    esp=aes256-sha256!
    
    # Lifetime
    ikelifetime=24h
    lifetime=8h
    
    # DPD
    dpdaction=restart
    dpddelay=30s
""")
    
    print("\nFile: /etc/ipsec.secrets (or C:\\Program Files\\strongSwan\\etc\\ipsec.secrets)")
    print("-" * 80)
    print(f"{device2['hostname']} {device1['hostname']} : PSK \"ChangeThisStrongPreSharedKey123!@#\"")
    
    print("\n" + "="*80)


def print_next_steps():
    """Print next steps for manual configuration"""
    print("\n" + "="*80)
    print("NEXT STEPS")
    print("="*80)
    print("""
1. Install strongSwan on both devices:
   
   Windows:
   - Download from: https://www.strongswan.org/download.html
   - Install to default location: C:\\Program Files\\strongSwan
   
   Linux:
   - Ubuntu/Debian: sudo apt-get install strongswan
   - RHEL/CentOS: sudo yum install strongswan

2. Apply the configurations above to both devices
   - Copy the ipsec.conf content to the config file
   - Copy the ipsec.secrets content to the secrets file
   
3. Restart strongSwan:
   
   Windows:
   - Open Services (services.msc)
   - Restart "strongSwan IPsec Service"
   
   Linux:
   - sudo systemctl restart strongswan
   - sudo ipsec status

4. Test the tunnel:
   - Ping from Device 1 to Device 2: ping {DEVICE_2_IP}
   - Check tunnel status: ipsec statusall
   
5. Monitor on Central Server:
   - Open dashboard: {CENTRAL_SERVER}
   - Go to "Tunnels" tab
   - You should see the tunnel status and traffic

6. Send test traffic:
   - Use ping, curl, or any network tool
   - Traffic will be encrypted through the IPsec tunnel
   - Monitor in real-time on the dashboard
""")
    print("="*80)


def main():
    print("IPsec Tunnel Setup - Demo Configuration")
    print("="*80)
    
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
    
    # Generate certificates (optional, we'll use PSK for simplicity)
    # generate_certificates(device1)
    # generate_certificates(device2)
    
    # Print configurations
    print_strongswan_config(device1, device2, tunnel)
    
    # Print next steps
    print_next_steps()
    
    print("\n✓ Setup script completed successfully!")
    print(f"✓ Tunnel registered in central server with ID: {tunnel['id']}")


if __name__ == "__main__":
    main()
