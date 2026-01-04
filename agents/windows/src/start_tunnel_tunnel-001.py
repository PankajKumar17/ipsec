import os
import sys
import time
import logging
import requests
import json
from datetime import datetime

# Fix Windows console encoding
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Configure logging
log_file = os.path.join(os.path.dirname(__file__), 'tunnel_tunnel-001.log')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file),
        logging.StreamHandler()
    ]
)

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

from common.models import (
    TunnelConfig, ConnectionType, PeerConfig, LocalConfig,
    IKEProposal, ESPProposal, TrafficSelector, NetworkSubnet,
    AuthMethod, EncryptionAlgorithm, IntegrityAlgorithm, DHGroup
)
from wfp_manager import WFPManager
from policy_manager import WindowsPolicyManager
from tunnel_manager import WindowsTunnelManager

WINTUN_DLL_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'wintun.dll'))

print('=' * 60)
print('Creating tunnel tunnel-001 to 10.221.108.1:5500')
print('=' * 60)

# Initialize managers
print('[1/4] Initializing WFP manager...')
wfp = WFPManager()
wfp.initialize()

print('[2/4] Initializing policy manager...')
policy_mgr = WindowsPolicyManager(wfp)
policy_mgr.initialize()

print('[3/4] Initializing tunnel manager...')
tunnel_mgr = WindowsTunnelManager(
    wfp_manager=wfp,
    policy_manager=policy_mgr,
    wintun_dll_path=WINTUN_DLL_PATH
)

if not tunnel_mgr.initialize():
    print('ERROR: Failed to initialize tunnel manager')
    sys.exit(1)

# Create tunnel config
tunnel = TunnelConfig(
    id='tunnel-001',
    name='Custom Tunnel tunnel-001',
    type=ConnectionType.HOST_TO_HOST,
    local=LocalConfig(
        identifier='windows-client',
        address='0.0.0.0',
        port=5500,
        nat_t_port=5500
    ),
    peer=PeerConfig(
        identifier='peer-10.221.108.1',
        address='10.221.108.1',
        port=5500,
        nat_t_port=5500,
        auth_method=AuthMethod.PSK,
        psk='test-shared-secret-123'
    ),
    ike_proposal=IKEProposal(
        encryption=EncryptionAlgorithm.AES_256_GCM,
        integrity=IntegrityAlgorithm.SHA256,
        dh_group=DHGroup.DH19,
        lifetime=28800
    ),
    esp_proposal=ESPProposal(
        encryption=EncryptionAlgorithm.AES_256_GCM,
        integrity=IntegrityAlgorithm.SHA256,
        lifetime=3600
    ),
    traffic_selectors=[
        TrafficSelector(
            local_subnets=[NetworkSubnet.from_cidr('0.0.0.0/0')],
            remote_subnets=[NetworkSubnet.from_cidr('0.0.0.0/0')],
            protocol='any'
        )
    ],
    enabled=True
)

print('[4/4] Creating tunnel to 10.221.108.1...')
result = tunnel_mgr.add_tunnel(tunnel, route_metric=10)

if result:
    print('Tunnel created successfully!')
    print('Status: UP')
    print('=' * 60)
    
    # Dashboard configuration
    import socket
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
    
    dashboard_base = 'http://10.221.108.1:8443/api/v1'
    start_time = datetime.utcnow()
    device_id = None
    tunnel_id = None
    
    # Get local IP address
    local_ip = '0.0.0.0'
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('10.221.108.1', 5500))
        local_ip = s.getsockname()[0]
        s.close()
    except:
        pass
    
    hostname = socket.gethostname()
    
    # Step 1: Register device
    try:
        print(f'[DASHBOARD] Registering device {hostname} at {local_ip}...')
        device_payload = {
            'hostname': hostname,
            'os_type': 'windows',
            'os_version': 'Windows 11',
            'agent_version': '1.0.0',
            'ip_addresses': [local_ip]
        }
        resp = requests.post(f'{dashboard_base}/devices/register', json=device_payload, timeout=5, verify=False)
        if resp.status_code in [200, 201]:
            device_id = resp.json().get('device_id')
            print(f'[DASHBOARD] Device registered: ID={device_id}')
        else:
            print(f'[DASHBOARD] Device registration failed: {resp.status_code}')
    except Exception as e:
        print(f'[DASHBOARD] Device registration error: {e}')
    
    # Step 2: Create tunnel in dashboard
    if device_id:
        try:
            print(f'[DASHBOARD] Creating tunnel tunnel-001...')
            tunnel_payload = {
                'name': 'Custom Tunnel tunnel-001',
                'device_id': device_id,
                'local_address': local_ip,
                'local_subnet': '10.255.0.5/30',
                'remote_gateway': '10.221.108.1',
                'remote_subnet': '10.255.0.6/30',
                'ipsec_mode': 'esp-tunnel',
                'encryption_algorithm': 'aes256gcm',
                'integrity_algorithm': 'sha256',
                'dh_group': 'ecdhp256',
                'psk': 'test-shared-secret-123',
                'auto_start': False
            }
            resp = requests.post(f'{dashboard_base}/tunnels', json=tunnel_payload, timeout=5, verify=False)
            if resp.status_code in [200, 201]:
                tunnel_id = resp.json().get('tunnel', {}).get('id')
                print(f'[DASHBOARD] Tunnel created: ID={tunnel_id}')
            else:
                print(f'[DASHBOARD] Tunnel creation failed: {resp.status_code} - {resp.text}')
        except Exception as e:
            print(f'[DASHBOARD] Tunnel creation error: {e}')
    
    # Step 3: Keep running and update stats
    try:
        while True:
            time.sleep(5)
            tunnels = tunnel_mgr.list_tunnels()
            for t in tunnels:
                if t['id'] == 'tunnel-001':
                    bytes_in = t['bytes_in']
                    bytes_out = t['bytes_out']
                    packets_in = t.get('packets_in', 0)
                    packets_out = t.get('packets_out', 0)
                    print(f'Stats - Bytes In: {bytes_in}, Bytes Out: {bytes_out}')
                    
                    # Update stats in dashboard
                    if tunnel_id:
                        try:
                            stats_payload = {
                                'ike_state': 'established',
                                'child_state': 'established',
                                'bytes_in': bytes_in,
                                'bytes_out': bytes_out,
                                'packets_in': packets_in,
                                'packets_out': packets_out
                            }
                            requests.post(f'{dashboard_base}/tunnels/{tunnel_id}/stats', 
                                        json=stats_payload, timeout=2, verify=False)
                        except Exception as e:
                            pass  # Silently ignore dashboard errors
    except KeyboardInterrupt:
        print('Stopping tunnel...')
else:
    print('ERROR: Failed to create tunnel')
    sys.exit(1)
