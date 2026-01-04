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
    dashboard_url = 'http://10.221.108.1:8443/api/v1/tunnels/stats'
    start_time = datetime.utcnow()
    
    # Keep running and show stats
    try:
        while True:
            time.sleep(5)
            tunnels = tunnel_mgr.list_tunnels()
            for t in tunnels:
                if t['id'] == 'tunnel-001':
                    bytes_in = t['bytes_in']
                    bytes_out = t['bytes_out']
                    print(f'Stats - Bytes In: {bytes_in}, Bytes Out: {bytes_out}')
                    
                    # Send stats to dashboard
                    try:
                        uptime = int((datetime.utcnow() - start_time).total_seconds())
                        payload = {
                            'tunnel_id': 'tunnel-001',
                            'name': 'Custom Tunnel tunnel-001',
                            'status': 'UP',
                            'peer_address': '10.221.108.1',
                            'peer_port': 5500,
                            'local_vip': '10.255.0.5',
                            'peer_vip': '10.255.0.6',
                            'bytes_in': bytes_in,
                            'bytes_out': bytes_out,
                            'uptime_seconds': uptime
                        }
                        requests.post(dashboard_url, json=payload, timeout=2, verify=False)
                    except Exception as e:
                        pass  # Silently ignore dashboard errors
    except KeyboardInterrupt:
        print('Stopping tunnel...')
else:
    print('ERROR: Failed to create tunnel')
    sys.exit(1)
