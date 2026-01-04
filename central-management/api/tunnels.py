"""
Tunnels API Endpoints
"""

from datetime import datetime
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt

from database import db
from models.tunnel import Tunnel, TunnelStatus, TunnelState, IPsecMode

bp = Blueprint('tunnels', __name__)


def require_role(*roles):
    """Decorator to require specific roles."""
    from functools import wraps
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            jwt_data = get_jwt()
            user_role = jwt_data.get('role', 'viewer')
            if user_role not in roles:
                return jsonify({'status': 'error', 'message': 'Insufficient permissions'}), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator


@bp.route('', methods=['GET'])
# @jwt_required()  # Allow agents to poll without JWT
def list_tunnels():
    """
    List all tunnels.
    
    Query Parameters:
        device_id: Filter by device (required for agents)
        state: Filter by state (established, disconnected, error)
        page: Page number
        per_page: Items per page
    """
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    device_id = request.args.get('device_id')
    state = request.args.get('state')
    
    query = Tunnel.query.filter_by(is_active=True)
    
    if device_id:
        # Agents may register multiple times (e.g., hostname changes), creating multiple
        # device rows with the same IP. For polling, match tunnels either by explicit
        # device_id OR by local_address == device.ip_address (agent's local endpoint).
        from models.device import Device

        device = Device.query.get(device_id)
        if device:
            query = query.filter((Tunnel.device_id == device_id) | (Tunnel.local_address == device.ip_address))
        else:
            query = query.filter_by(device_id=device_id)
    
    if state:
        try:
            tunnel_state = TunnelState(state)
            query = query.filter((Tunnel.ike_state == tunnel_state) | 
                                (Tunnel.child_state == tunnel_state))
        except ValueError:
            pass
    
    pagination = query.order_by(Tunnel.name).paginate(page=page, per_page=per_page)
    
    return jsonify({
        'status': 'success',
        'tunnels': [t.to_dict() for t in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages
    })


@bp.route('', methods=['POST'])
# @jwt_required()
# @require_role('admin', 'operator')
def create_tunnel():
    """
    Create a new IPsec tunnel.
    
    Request Body:
        name: Tunnel name
        device_id: Device ID to create tunnel on (or source_device_id)
        destination_device_id: ID of the destination device (optional, preferred over remote_gateway)
        local_address: Local IP address (optional, inferred from device)
        local_subnet: Local subnet (CIDR) (optional, inferred from device)
        remote_gateway: Remote gateway IP (optional if destination_device_id provided)
        remote_subnet: Remote subnet (CIDR) (optional, inferred from dest device)
        ipsec_mode: IPsec mode
        encryption_algorithm: Encryption algorithm
        integrity_algorithm: Integrity algorithm
        dh_group: DH group
        psk: Pre-shared Key
    """
    from models.device import Device, OperatingSystem
    from models.policy import Policy
    
    data = request.get_json()
    
    if not data:
        return jsonify({'status': 'error', 'message': 'Request body required'}), 400
    
    # Handle UI mapping
    if 'source_device_id' in data:
        data['device_id'] = data['source_device_id']
        
    # Validate device exists
    if 'device_id' not in data:
         return jsonify({'status': 'error', 'message': 'Missing device_id or source_device_id'}), 400
         
    device = Device.query.get(data['device_id'])
    if not device:
        return jsonify({'status': 'error', 'message': 'Source device not found'}), 404

    # Infer local address/subnet if missing
    if 'local_address' not in data:
        data['local_address'] = device.ip_address
    if 'local_subnet' not in data:
        data['local_subnet'] = device.local_subnets[0] if device.local_subnets else f"{device.ip_address}/32"

    # Resolve destination device
    dest_device = None
    if 'destination_device_id' in data:
        dest_device = Device.query.get(data['destination_device_id'])
        if dest_device:
            data['remote_gateway'] = dest_device.ip_address
            if 'remote_subnet' not in data:
                data['remote_subnet'] = dest_device.local_subnets[0] if dest_device.local_subnets else f"{dest_device.ip_address}/32"
    
    # Validate required fields
    required = ['name', 'local_address', 'remote_gateway']
    missing = [f for f in required if f not in data]
    if missing:
        return jsonify({
            'status': 'error',
            'message': f'Missing required fields: {", ".join(missing)}'
        }), 400
    
    # Validate policy if provided
    if data.get('policy_id'):
        policy = Policy.query.get(data['policy_id'])
        if not policy:
            return jsonify({'status': 'error', 'message': 'Policy not found'}), 404
    
    # Parse IPsec mode
    ipsec_mode = IPsecMode.ESP_TUNNEL  # default
    if data.get('ipsec_mode'):
        try:
            # Handle UI sending "ESP Tunnel" with space
            mode_str = data['ipsec_mode'].lower().replace(' ', '-')
            ipsec_mode = IPsecMode(mode_str)
        except ValueError:
            # Fallback or error
            pass
            
    psk = data.get('psk', 'ChangeMe123!')
    base_config = data.get('config', {}) or {}

    # Helper to generate config
    def generate_config(dev, local_ip, local_sub, remote_ip, remote_sub, role='local'):
        conf = {}
        if not dev: return conf
        
        # Linux Config (swanctl)
        if dev.os_type and 'linux' in dev.os_type.value:
            conf['swanctl_conf'] = f"""connections {{
   {data['name']} {{
      version = 2
      local_addrs = {local_ip}
      remote_addrs = {remote_ip}
      proposals = {data.get('encryption_algorithm', 'aes256')}-{data.get('integrity_algorithm', 'sha256')}-{data.get('dh_group', 'modp2048')}
      
      local {{
         auth = psk
         id = {local_ip}
      }}
      remote {{
         auth = psk
         id = {remote_ip}
      }}
      
      children {{
         net {{
            local_ts = {local_sub}
            remote_ts = {remote_sub}
            mode = tunnel
            esp_proposals = {data.get('encryption_algorithm', 'aes256')}-{data.get('integrity_algorithm', 'sha256')}
         }}
      }}
   }}
}}
secrets {{
   ike-{data['name']} {{
      id = {remote_ip}
      secret = "{psk}"
   }}
}}"""

        # Windows Config (PowerShell)
        elif dev.os_type == OperatingSystem.WINDOWS:
            conf['powershell_script'] = f"""
$VpnName = "{data['name']}"
$ServerIP = "{remote_ip}"
$Psk = "{psk}"

Add-VpnConnection -Name $VpnName -ServerAddress $ServerIP -TunnelType IKEv2 -AuthenticationMethod MachineCertificate -EncryptionLevel Required -PassThru

# Set PSK (Windows usually requires certs for IKEv2 machine auth, but for L2TP/IPsec it uses PSK. 
# For pure IKEv2 with PSK, it's tricky on Windows native client without specific registry keys or EAP.
# Assuming Certificate for now based on previous context, or we can use EAP-MSCHAPv2 if user/pass)
# But user asked for PSK. Windows Native IKEv2 PSK is not standard in UI.
# We will assume the user might use the custom agent or this is a placeholder.
"""
        return conf

    # Generate config for source
    local_subnet = data.get('local_subnet', f"{data['local_address']}/32")
    remote_subnet = data.get('remote_subnet', f"{data['remote_gateway']}/32")
    
    tunnel_config = dict(base_config)
    tunnel_config.update(generate_config(device, data['local_address'], local_subnet, data['remote_gateway'], remote_subnet))

    tunnel = Tunnel(
        name=data['name'],
        device_id=device.id,
        local_address=data['local_address'],
        local_subnet=local_subnet,
        remote_gateway=data['remote_gateway'],
        remote_subnet=remote_subnet,
        remote_id=data.get('remote_id'),
        ipsec_mode=ipsec_mode,
        encryption_algorithm=data.get('encryption_algorithm', 'aes256'),
        integrity_algorithm=data.get('integrity_algorithm', 'sha256'),
        dh_group=data.get('dh_group', 'modp2048'),
        psk=psk,
        policy_id=data.get('policy_id'),
        auto_start=data.get('auto_start', True),
        config=tunnel_config
    )

    db.session.add(tunnel)

    # Create peer tunnel
    peer_tunnel = None
    if dest_device and dest_device.id != device.id:
        peer_name = f"{data['name']}-peer"
        peer_config = dict(base_config)
        peer_config.setdefault('paired_tunnel_name', data['name'])
        
        # Generate config for peer
        peer_config.update(generate_config(dest_device, data['remote_gateway'], data['remote_subnet'], data['local_address'], data['local_subnet']))

        peer_tunnel = Tunnel(
            name=peer_name,
            device_id=dest_device.id,
            local_address=data['remote_gateway'],
            local_subnet=data.get('remote_subnet'),
            remote_gateway=data['local_address'],
            remote_subnet=data.get('local_subnet'),
            remote_id=data.get('local_address'),
            ipsec_mode=ipsec_mode,
            encryption_algorithm=data.get('encryption_algorithm', 'aes256'),
            integrity_algorithm=data.get('integrity_algorithm', 'sha256'),
            dh_group=data.get('dh_group', 'modp2048'),
            psk=psk,
            policy_id=data.get('policy_id'),
            auto_start=data.get('auto_start', True),
            config=peer_config
        )
        db.session.add(peer_tunnel)
    elif not dest_device:
        # Try to find peer by IP if ID not provided (legacy behavior)
        peer_device = Device.query.filter_by(ip_address=data['remote_gateway'], is_active=True).first()
        if peer_device and peer_device.id != device.id:
             # ... (similar logic for legacy peer creation if needed, but skipping for brevity as UI uses IDs)
             pass

    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Tunnel created successfully',
        'tunnel': tunnel.to_dict(),
        'peer_tunnel': peer_tunnel.to_dict() if peer_tunnel else None
    }), 201


@bp.route('/<tunnel_id>', methods=['GET'])
# @jwt_required()
def get_tunnel(tunnel_id):
    """
    Get tunnel details by ID.
    """
    tunnel = Tunnel.query.get(tunnel_id)
    
    if not tunnel:
        return jsonify({'status': 'error', 'message': 'Tunnel not found'}), 404
    
    return jsonify({
        'status': 'success',
        'tunnel': tunnel.to_dict(include_stats=True)
    })


@bp.route('/<tunnel_id>', methods=['PATCH', 'PUT'])
# @jwt_required()
# @require_role('admin', 'operator')
def update_tunnel(tunnel_id):
    """
    Update an existing IPsec tunnel configuration.
    
    Request Body (all optional):
        name: Tunnel name
        description: Tunnel description
        local_endpoint: Local IP address
        remote_endpoint: Remote IP address
        local_subnet: Local subnet (e.g., 10.0.1.0/24)
        remote_subnet: Remote subnet (e.g., 10.0.2.0/24)
        psk: Pre-shared key
        ipsec_mode: IPsec mode (esp-tunnel, esp-transport, ah-tunnel, ah-transport, esp-ah-tunnel, esp-ah-transport)
        encryption: Encryption algorithm
        integrity: Integrity algorithm
        dh_group: Diffie-Hellman group
        pfs: Perfect Forward Secrecy (yes/no)
        ike_version: IKE version (ikev1/ikev2)
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'status': 'error', 'message': 'No data provided'}), 400
    
    tunnel = Tunnel.query.get(tunnel_id)
    
    if not tunnel:
        return jsonify({'status': 'error', 'message': 'Tunnel not found'}), 404
    
    # Validate IPsec mode if provided
    if 'ipsec_mode' in data:
        try:
            ipsec_mode = IPsecMode(data['ipsec_mode'])
            tunnel.ipsec_mode = ipsec_mode
        except ValueError:
            valid_modes = [mode.value for mode in IPsecMode]
            return jsonify({
                'status': 'error',
                'message': f'Invalid IPsec mode. Must be one of: {", ".join(valid_modes)}'
            }), 400
    
    # Update simple fields - map to actual column names
    field_mapping = {
        'name': 'name',
        'description': 'description',
        'local_endpoint': 'local_address',
        'remote_endpoint': 'remote_gateway',
        'local_subnet': 'local_subnet',
        'remote_subnet': 'remote_subnet',
        'encryption': 'encryption_algorithm',
        'integrity': 'integrity_algorithm',
        'dh_group': 'dh_group'
    }
    
    for request_field, db_field in field_mapping.items():
        if request_field in data:
            setattr(tunnel, db_field, data[request_field])
    
    # Handle IKE version (convert to integer)
    if 'ike_version' in data:
        ike_ver = data['ike_version']
        if ike_ver in ['ikev1', '1']:
            tunnel.ike_version = 1
        elif ike_ver in ['ikev2', '2']:
            tunnel.ike_version = 2
    
    tunnel.updated_at = datetime.utcnow()
    
    try:
        db.session.commit()
        return jsonify({
            'status': 'success',
            'message': 'Tunnel updated successfully',
            'tunnel': tunnel.to_dict()
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'status': 'error',
            'message': f'Failed to update tunnel: {str(e)}'
        }), 500


@bp.route('/<tunnel_id>', methods=['DELETE'])
# @jwt_required()
# @require_role('admin', 'operator')
def delete_tunnel(tunnel_id):
    """
    Delete a tunnel.
    """
    tunnel = Tunnel.query.get(tunnel_id)
    
    if not tunnel:
        return jsonify({'status': 'error', 'message': 'Tunnel not found'}), 404
    
    tunnel_name = tunnel.name
    
    try:
        db.session.delete(tunnel)
        db.session.commit()
        return jsonify({
            'status': 'success',
            'message': f'Tunnel {tunnel_name} deleted successfully'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'status': 'error',
            'message': f'Failed to delete tunnel: {str(e)}'
        }), 500


@bp.route('/<tunnel_id>/status', methods=['GET'])
@jwt_required()
def get_tunnel_status(tunnel_id):
    """
    Get current tunnel status and statistics.
    """
    tunnel = Tunnel.query.get(tunnel_id)
    
    if not tunnel:
        return jsonify({'status': 'error', 'message': 'Tunnel not found'}), 404
    
    # Get recent status history
    recent_statuses = TunnelStatus.query.filter_by(tunnel_id=tunnel_id)\
        .order_by(TunnelStatus.recorded_at.desc()).limit(10).all()
    
    return jsonify({
        'status': 'success',
        'tunnel_status': {
            'id': tunnel.id,
            'name': tunnel.name,
            'ike_state': tunnel.ike_state.value if tunnel.ike_state else None,
            'child_state': tunnel.child_state.value if tunnel.child_state else None,
            'is_connected': tunnel.is_connected,
            'stats': {
                'bytes_in': tunnel.bytes_in,
                'bytes_out': tunnel.bytes_out,
                'packets_in': tunnel.packets_in,
                'packets_out': tunnel.packets_out
            },
            'last_error': tunnel.last_error,
            'error_count': tunnel.error_count,
            'last_status_update': tunnel.last_status_update.isoformat() if tunnel.last_status_update else None,
            'ike_established_at': tunnel.ike_established_at.isoformat() if tunnel.ike_established_at else None,
            'history': [s.to_dict() for s in recent_statuses]
        }
    })


@bp.route('/<tunnel_id>/restart', methods=['POST'])
@jwt_required()
@require_role('admin', 'operator')
def restart_tunnel(tunnel_id):
    """
    Restart a tunnel.
    """
    tunnel = Tunnel.query.get(tunnel_id)
    
    if not tunnel:
        return jsonify({'status': 'error', 'message': 'Tunnel not found'}), 404
    
    # In production, this would trigger an async task to restart the tunnel
    # on the associated device
    
    return jsonify({
        'status': 'success',
        'message': 'Tunnel restart initiated',
        'tunnel_id': tunnel_id
    })


@bp.route('/<tunnel_id>/stats', methods=['POST'])
def update_tunnel_stats(tunnel_id):
    """
    Update tunnel statistics (called by agents).
    """
    # Validate API key (optional for development)
    # api_key = request.headers.get('X-API-Key')
    # if not api_key:
    #     return jsonify({'status': 'error', 'message': 'API key required'}), 401
    
    tunnel = Tunnel.query.get(tunnel_id)
    
    if not tunnel:
        return jsonify({'status': 'error', 'message': 'Tunnel not found'}), 404
    
    data = request.get_json() or {}
    
    # Update state
    if 'ike_state' in data:
        tunnel.update_state(ike_state=data['ike_state'])
    if 'child_state' in data:
        tunnel.update_state(child_state=data['child_state'])
    
    # Update stats
    tunnel.update_stats(
        bytes_in=data.get('bytes_in', 0),
        bytes_out=data.get('bytes_out', 0),
        packets_in=data.get('packets_in', 0),
        packets_out=data.get('packets_out', 0)
    )
    
    # Record status snapshot
    status = TunnelStatus(
        tunnel_id=tunnel_id,
        ike_state=tunnel.ike_state,
        child_state=tunnel.child_state,
        bytes_in=tunnel.bytes_in,
        bytes_out=tunnel.bytes_out,
        packets_in=tunnel.packets_in,
        packets_out=tunnel.packets_out,
        latency_ms=data.get('latency_ms'),
        packet_loss_percent=data.get('packet_loss_percent'),
        error_message=data.get('error_message')
    )
    
    db.session.add(status)
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Statistics updated'
    })


@bp.route('/topology', methods=['GET'])
@jwt_required()
def get_tunnel_topology():
    """
    Get tunnel topology for visualization.
    
    Returns a graph representation of all tunnel connections.
    """
    from models.device import Device
    
    tunnels = Tunnel.query.filter_by(is_active=True).all()
    devices = Device.query.filter_by(is_active=True).all()
    
    # Build nodes
    nodes = []
    for device in devices:
        nodes.append({
            'id': device.id,
            'name': device.name,
            'type': 'device',
            'ip_address': device.ip_address,
            'os_type': device.os_type.value,
            'status': device.status.value
        })
    
    # Build edges
    edges = []
    for tunnel in tunnels:
        edges.append({
            'id': tunnel.id,
            'source': tunnel.device_id,
            'target_ip': tunnel.remote_gateway,
            'name': tunnel.name,
            'state': tunnel.child_state.value if tunnel.child_state else 'unknown',
            'is_connected': tunnel.is_connected
        })
    
    return jsonify({
        'status': 'success',
        'topology': {
            'nodes': nodes,
            'edges': edges
        }
    })


@bp.route('/summary', methods=['GET'])
@jwt_required()
def get_tunnels_summary():
    """
    Get summary of all tunnels.
    """
    total = Tunnel.query.filter_by(is_active=True).count()
    
    established = Tunnel.query.filter_by(
        is_active=True, 
        child_state=TunnelState.ESTABLISHED
    ).count()
    
    disconnected = Tunnel.query.filter_by(
        is_active=True, 
        child_state=TunnelState.DISCONNECTED
    ).count()
    
    error = Tunnel.query.filter_by(
        is_active=True, 
        child_state=TunnelState.ERROR
    ).count()
    
    # Calculate total traffic
    from sqlalchemy import func
    stats = db.session.query(
        func.sum(Tunnel.bytes_in),
        func.sum(Tunnel.bytes_out),
        func.sum(Tunnel.packets_in),
        func.sum(Tunnel.packets_out)
    ).filter(Tunnel.is_active == True).first()
    
    return jsonify({
        'status': 'success',
        'summary': {
            'total': total,
            'by_state': {
                'established': established,
                'disconnected': disconnected,
                'error': error,
                'other': total - established - disconnected - error
            },
            'total_traffic': {
                'bytes_in': stats[0] or 0,
                'bytes_out': stats[1] or 0,
                'packets_in': stats[2] or 0,
                'packets_out': stats[3] or 0
            }
        }
    })


@bp.route('/crypto-options', methods=['GET'])
def get_crypto_options():
    """
    Get available cryptographic options for IPsec tunnels.
    
    Returns:
        Available IPsec modes, encryption algorithms, integrity algorithms, and DH groups
    """
    return jsonify({
        'status': 'success',
        'options': {
            'ipsec_modes': [
                {
                    'value': 'esp-tunnel',
                    'label': 'ESP Tunnel Mode',
                    'description': 'Encrypts entire IP packet with new IP header',
                    'protocol': 'ESP (50)',
                    'use_case': 'Site-to-site VPN, Gateway-to-gateway'
                },
                {
                    'value': 'esp-transport',
                    'label': 'ESP Transport Mode',
                    'description': 'Encrypts payload, preserves original IP header',
                    'protocol': 'ESP (50)',
                    'use_case': 'Host-to-host, End-to-end'
                },
                {
                    'value': 'ah-tunnel',
                    'label': 'AH Tunnel Mode',
                    'description': 'Authentication only, entire packet in new IP header',
                    'protocol': 'AH (51)',
                    'use_case': 'Authentication without encryption'
                },
                {
                    'value': 'ah-transport',
                    'label': 'AH Transport Mode',
                    'description': 'Authentication only, original IP header preserved',
                    'protocol': 'AH (51)',
                    'use_case': 'Host-to-host authentication'
                },
                {
                    'value': 'esp-ah-tunnel',
                    'label': 'ESP+AH Tunnel Mode',
                    'description': 'Combined encryption and authentication in tunnel',
                    'protocol': 'ESP (50) + AH (51)',
                    'use_case': 'Maximum security site-to-site VPN'
                },
                {
                    'value': 'esp-ah-transport',
                    'label': 'ESP+AH Transport Mode',
                    'description': 'Combined encryption and authentication in transport',
                    'protocol': 'ESP (50) + AH (51)',
                    'use_case': 'Maximum security host-to-host'
                }
            ],
            'encryption_algorithms': [
                {'value': 'aes128', 'label': 'AES-128-CBC', 'recommended': True},
                {'value': 'aes192', 'label': 'AES-192-CBC', 'recommended': True},
                {'value': 'aes256', 'label': 'AES-256-CBC', 'recommended': True},
                {'value': '3des', 'label': '3DES', 'recommended': False, 'note': 'Legacy'},
                {'value': 'aes128gcm', 'label': 'AES-128-GCM (AEAD)', 'recommended': True},
                {'value': 'aes192gcm', 'label': 'AES-192-GCM (AEAD)', 'recommended': True},
                {'value': 'aes256gcm', 'label': 'AES-256-GCM (AEAD)', 'recommended': True},
                {'value': 'aes128gmac', 'label': 'AES-128-GMAC', 'recommended': True},
                {'value': 'aes192gmac', 'label': 'AES-192-GMAC', 'recommended': True},
                {'value': 'aes256gmac', 'label': 'AES-256-GMAC', 'recommended': True}
            ],
            'integrity_algorithms': [
                {'value': 'sha1', 'label': 'SHA-1', 'recommended': False, 'note': 'Legacy'},
                {'value': 'sha256', 'label': 'SHA-256', 'recommended': True},
                {'value': 'md5', 'label': 'MD5', 'recommended': False, 'note': 'Not recommended'}
            ],
            'dh_groups': [
                {'value': 'dhgroup1', 'label': 'Group 1 (768-bit)', 'recommended': False, 'note': 'Legacy'},
                {'value': 'dhgroup2', 'label': 'Group 2 (1024-bit)', 'recommended': False},
                {'value': 'dhgroup14', 'label': 'Group 14 (2048-bit)', 'recommended': True},
                {'value': 'dhgroup24', 'label': 'Group 24 (2048-bit Modp256)', 'recommended': True},
                {'value': 'ecdhp256', 'label': 'Group 19 (ECP-256)', 'recommended': True},
                {'value': 'ecdhp384', 'label': 'Group 20 (ECP-384)', 'recommended': True}
            ],
            'platform_notes': {
                'windows': {
                    'supported_integrity': ['sha1', 'sha256', 'md5'],
                    'not_supported': ['sha384', 'sha512'],
                    'note': 'Windows netsh only supports SHA-1, SHA-256, MD5 for standard ESP/AH'
                },
                'linux': {
                    'supported_integrity': ['sha1', 'sha256', 'sha384', 'sha512'],
                    'strongswan_versions': '5.x+',
                    'note': 'StrongSwan supports all algorithms'
                },
                'macos': {
                    'supported_integrity': ['sha1', 'sha256'],
                    'note': 'Native macOS IPsec via setkey/racoon'
                }
            }
        }
    })


@bp.route('/stats', methods=['POST'])
def report_tunnel_stats():
    """
    Update tunnel statistics from agent.
    
    Request Body:
        tunnel_id: Tunnel identifier
        name: Tunnel name
        status: UP/DOWN
        peer_address: Remote peer IP
        peer_port: Remote peer port
        local_vip: Local virtual IP
        peer_vip: Peer virtual IP
        bytes_in: Bytes received
        bytes_out: Bytes sent
        uptime_seconds: Tunnel uptime
    """
    try:
        data = request.get_json()
        
        if not data or 'tunnel_id' not in data:
            return jsonify({'status': 'error', 'message': 'tunnel_id required'}), 400
        
        tunnel_id = data['tunnel_id']
        
        # Find existing tunnel or create new one
        tunnel = Tunnel.query.filter_by(name=data.get('name', tunnel_id)).first()
        
        if not tunnel:
            # Create new tunnel entry
            tunnel = Tunnel(
                name=data.get('name', tunnel_id),
                remote_gateway=data.get('peer_address'),
                remote_subnet=data.get('peer_vip', '0.0.0.0/0'),
                local_subnet=data.get('local_vip', '0.0.0.0/0'),
                ipsec_mode=IPsecMode.TUNNEL,
                is_active=True
            )
            db.session.add(tunnel)
        
        # Update stats
        if data.get('status') == 'UP':
            tunnel.ike_state = TunnelState.ESTABLISHED
            tunnel.child_state = TunnelState.ESTABLISHED
        else:
            tunnel.ike_state = TunnelState.DISCONNECTED
            tunnel.child_state = TunnelState.DISCONNECTED
        
        tunnel.bytes_in = data.get('bytes_in', 0)
        tunnel.bytes_out = data.get('bytes_out', 0)
        tunnel.last_seen = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': 'Tunnel stats updated',
            'tunnel_id': tunnel.id
        })
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'status': 'error', 'message': str(e)}), 500
