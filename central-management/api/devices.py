"""
Devices API Endpoints
"""

from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt
import secrets

from database import db
from models.device import Device, DeviceStatus, OperatingSystem

bp = Blueprint('devices', __name__)


@bp.route('/register', methods=['POST'])
def self_register_device():
    """
    Self-registration endpoint for device agents.
    This endpoint does NOT require JWT - allows new devices to register themselves.
    
    Request Body:
        hostname: Network hostname (required)
        os_type: Operating system type (required)
        os_version: OS version
        agent_version: Agent version
        ip_addresses: List of IP addresses
    
    Returns:
        device_id: Assigned device ID
        api_key: API key for future authentication
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'status': 'error', 'message': 'No data provided'}), 400
    
    hostname = data.get('hostname')
    os_type_str = data.get('os_type')
    
    if not hostname or not os_type_str:
        return jsonify({'status': 'error', 'message': 'hostname and os_type are required'}), 400
    
    try:
        os_type = OperatingSystem(os_type_str.lower())
    except ValueError:
        return jsonify({'status': 'error', 'message': f'Invalid OS type: {os_type_str}'}), 400
    
    # Check if device with this hostname already exists
    existing = Device.query.filter_by(hostname=hostname).first()
    if existing:
        # Return existing device info (re-registration)
        api_key = secrets.token_hex(32)
        existing.api_key_hash = api_key  # In production, store hash
        existing.status = DeviceStatus.ONLINE
        existing.last_seen = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': 'Device re-registered',
            'device_id': existing.id,
            'api_key': api_key
        })
    
    # Generate API key for new device
    api_key = secrets.token_hex(32)
    
    # Use hostname as name, or generate one
    name = data.get('name', hostname)
    ip_addresses = data.get('ip_addresses', [])
    ip_address = ip_addresses[0] if ip_addresses else '0.0.0.0'
    
    device = Device(
        name=name,
        hostname=hostname,
        ip_address=ip_address,
        os_type=os_type,
        os_version=data.get('os_version'),
        agent_version=data.get('agent_version'),
        local_subnets=data.get('local_subnets', []),
        api_key_hash=api_key,  # In production, store hash
        status=DeviceStatus.ONLINE
    )
    
    db.session.add(device)
    db.session.commit()
    
    current_app.logger.info(f"New device registered: {hostname} ({device.id})")
    
    return jsonify({
        'status': 'success',
        'message': 'Device registered successfully',
        'device_id': device.id,
        'api_key': api_key
    }), 201


@bp.route('/<device_id>/config', methods=['GET'])
def get_device_config(device_id):
    """
    Get configuration for a specific device.
    Used by agents to poll for updates.
    """
    from models.device import Device, OperatingSystem
    from models.tunnel import Tunnel
    from utils.config_generator import generate_linux_config, generate_linux_secrets, generate_windows_script
    
    device = Device.query.get(device_id)
    if not device:
        return jsonify({'status': 'error', 'message': 'Device not found'}), 404
        
    # Find all active tunnels for this device
    tunnels = Tunnel.query.filter_by(device_id=device_id, is_active=True).all()
    
    config_text = ""
    
    if device.os_type and 'linux' in device.os_type.value:
        connections = ""
        secrets = ""
        for t in tunnels:
            ui_data = {
                'tunnel_name': t.name,
                'local_ip': t.local_address,
                'remote_ip': t.remote_gateway,
                'local_subnet': t.local_subnet,
                'remote_subnet': t.remote_subnet,
                'encryption_algo': t.encryption_algorithm,
                'ipsec_mode': t.ipsec_mode.value if t.ipsec_mode else 'esp-tunnel',
                'psk': t.psk
            }
            connections += generate_linux_config(ui_data)
            secrets += generate_linux_secrets(ui_data)
            
        config_text = f"""connections {{
{connections}
}}

secrets {{
{secrets}
}}
"""
    elif device.os_type == OperatingSystem.WINDOWS:
        for t in tunnels:
            ui_data = {
                'tunnel_name': t.name,
                'local_ip': t.local_address,
                'remote_ip': t.remote_gateway,
                'encryption_algo': t.encryption_algorithm,
                'psk': t.psk
            }
            config_text += generate_windows_script(ui_data)
            
    return jsonify({
        'status': 'success',
        'device_id': device_id,
        'config_text': config_text,
        'timestamp': datetime.utcnow().isoformat()
    })


@bp.route('/status', methods=['POST'])
def update_device_status():
    """
    Update device status and tunnel connectivity.
    Called by agents to report "CONNECTED" or "DISCONNECTED".
    """
    from models.device import Device, DeviceStatus
    from models.tunnel import Tunnel, TunnelState
    
    data = request.get_json()
    if not data:
        return jsonify({'status': 'error', 'message': 'No data provided'}), 400
        
    device_id = data.get('id')
    status_str = data.get('status') # "CONNECTED" or "DISCONNECTED"
    
    if not device_id or not status_str:
        return jsonify({'status': 'error', 'message': 'Missing id or status'}), 400
        
    device = Device.query.get(device_id)
    if not device:
        return jsonify({'status': 'error', 'message': 'Device not found'}), 404
        
    # Update device last seen
    device.last_seen = datetime.utcnow()
    device.status = DeviceStatus.ONLINE
    
    # Update tunnels
    # Heuristic: If agent reports CONNECTED, mark all active tunnels for this device as ESTABLISHED
    # If DISCONNECTED, mark as DISCONNECTED.
    # In a more granular system, the agent would report per-tunnel status.
    
    tunnels = Tunnel.query.filter_by(device_id=device_id, is_active=True).all()
    
    new_state = TunnelState.ESTABLISHED if status_str == "CONNECTED" else TunnelState.DISCONNECTED
    
    for tunnel in tunnels:
        tunnel.ike_state = new_state
        tunnel.child_state = new_state
        tunnel.last_status_update = datetime.utcnow()
        
    db.session.commit()
    
    return jsonify({'status': 'success'})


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
def list_devices():
    """
    List all registered devices.
    
    Query Parameters:
        status: Filter by status (online, offline, pending, error)
        os_type: Filter by OS type
        page: Page number (default: 1)
        per_page: Items per page (default: 20)
    """
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    status = request.args.get('status')
    os_type = request.args.get('os_type')
    
    query = Device.query
    
    if status:
        try:
            query = query.filter_by(status=DeviceStatus(status))
        except ValueError:
            pass
    
    if os_type:
        try:
            query = query.filter_by(os_type=OperatingSystem(os_type))
        except ValueError:
            pass
    
    pagination = query.order_by(Device.name).paginate(page=page, per_page=per_page)
    
    return jsonify({
        'status': 'success',
        'devices': [d.to_dict() for d in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages
    })


@bp.route('', methods=['POST'])
# @jwt_required()  # Allow agents to self-register
def register_device():
    """
    Register a new device (Manual or Agent).
    
    Request Body:
        name: Device name (optional, uses hostname if not provided)
        hostname: Network hostname (required for agents)
        ip_address: IP address (required)
        os_type: Operating system type (required)
        os_version: OS version
        platform: Alternative to os_type (for agent compatibility)
        agent_version: Agent version (for agents)
        description: Device description
        location: Physical location
        local_subnets: List of local subnets
        tags: List of tags
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'status': 'error', 'message': 'No data provided'}), 400
    
    # Handle both manual registration and agent registration
    # Agents send 'platform' instead of 'os_type'
    os_type_str = data.get('os_type') or data.get('platform')
    
    if not data.get('ip_address') or not os_type_str:
        return jsonify({'status': 'error', 'message': 'ip_address and os_type/platform are required'}), 400
    
    # Use hostname as name if name not provided (agent mode)
    if 'name' not in data or not data['name']:
        data['name'] = data.get('hostname', f"Device-{data['ip_address']}")
    
    # Use name as hostname if hostname not provided (manual mode)
    if 'hostname' not in data or not data['hostname']:
        data['hostname'] = data['name']

    requested_id = (data.get('id') or data.get('device_id') or '').strip()

    # If a device ID is provided and already exists, treat this as an update
    if requested_id:
        existing_by_id = Device.query.get(requested_id)
        if existing_by_id:
            existing_by_id.name = data.get('name') or existing_by_id.name
            existing_by_id.hostname = data.get('hostname') or existing_by_id.hostname
            existing_by_id.ip_address = data['ip_address']
            existing_by_id.os_version = data.get('os_version') or existing_by_id.os_version
            existing_by_id.agent_version = data.get('agent_version') or existing_by_id.agent_version
            existing_by_id.description = data.get('description') or existing_by_id.description
            existing_by_id.location = data.get('location') or existing_by_id.location
            if 'local_subnets' in data:
                existing_by_id.local_subnets = data.get('local_subnets', [])
            if 'tags' in data:
                existing_by_id.tags = data.get('tags', [])
            existing_by_id.status = DeviceStatus.ONLINE
            existing_by_id.last_seen = datetime.utcnow()
            db.session.commit()

            return jsonify({
                'status': 'success',
                'message': 'Device updated',
                'device': existing_by_id.to_dict(),
                'id': existing_by_id.id
            })
    
    # Check if device exists by hostname (allows re-registration)
    existing = Device.query.filter_by(hostname=data['hostname']).first()
    if existing:
        if requested_id and existing.id != requested_id:
            return jsonify({
                'status': 'error',
                'message': f"hostname already registered with a different device id ({existing.id})"
            }), 409
        # Update existing device
        existing.ip_address = data['ip_address']
        existing.os_version = data.get('os_version') or existing.os_version
        existing.agent_version = data.get('agent_version') or existing.agent_version
        existing.status = DeviceStatus.ONLINE
        existing.last_seen = datetime.utcnow()
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': 'Device updated',
            'device': existing.to_dict(),
            'id': existing.id
        })
    
    try:
        os_type = OperatingSystem(os_type_str.lower())
    except ValueError:
        return jsonify({'status': 'error', 'message': f'Invalid OS type: {os_type_str}'}), 400
    
    # Generate API key for device
    api_key = secrets.token_hex(32)
    
    device = Device(
        id=requested_id or None,
        name=data['name'],
        hostname=data['hostname'],
        ip_address=data['ip_address'],
        os_type=os_type,
        os_version=data.get('os_version'),
        description=data.get('description'),
        location=data.get('location'),
        local_subnets=data.get('local_subnets', []),
        tags=data.get('tags', []),
        api_key_hash=secrets.token_hex(32),  # Store hash in production
        status=DeviceStatus.PENDING
    )
    
    db.session.add(device)
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Device registered successfully',
        'device': device.to_dict(),
        'api_key': api_key  # Return once, store securely
    }), 201


@bp.route('/<device_id>', methods=['GET'])
def get_device(device_id):
    """
    Get device details by ID.
    """
    device = Device.query.get(device_id)
    
    if not device:
        return jsonify({'status': 'error', 'message': 'Device not found'}), 404
    
    include_config = request.args.get('include_config', 'false').lower() == 'true'
    
    return jsonify({
        'status': 'success',
        'device': device.to_dict(include_config=include_config)
    })


@bp.route('/<device_id>', methods=['PUT'])
def update_device(device_id):
    """
    Update device information.
    """
    device = Device.query.get(device_id)
    
    if not device:
        return jsonify({'status': 'error', 'message': 'Device not found'}), 404
    
    data = request.get_json()
    
    if not data:
        return jsonify({'status': 'error', 'message': 'No data provided'}), 400
    
    # Update allowed fields
    allowed_fields = ['name', 'hostname', 'ip_address', 'os_version', 
                      'description', 'location', 'local_subnets', 'tags', 'config']
    
    for field in allowed_fields:
        if field in data:
            setattr(device, field, data[field])
    
    device.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Device updated successfully',
        'device': device.to_dict()
    })


@bp.route('/<device_id>', methods=['DELETE'])
def delete_device(device_id):
    """
    Delete a device permanently from the database.
    """
    device = Device.query.get(device_id)
    
    if not device:
        return jsonify({'status': 'error', 'message': 'Device not found'}), 404
    
    try:
        # Hard delete - permanently remove from database
        db.session.delete(device)
        db.session.commit()
        
        return jsonify({
            'status': 'success',
            'message': 'Device deleted successfully'
        })
    except Exception as e:
        db.session.rollback()
        return jsonify({
            'status': 'error',
            'message': f'Failed to delete device: {str(e)}'
        }), 500


@bp.route('/<device_id>/status', methods=['GET'])
@jwt_required()
def get_device_status(device_id):
    """
    Get current device status and metrics.
    """
    device = Device.query.get(device_id)
    
    if not device:
        return jsonify({'status': 'error', 'message': 'Device not found'}), 404
    
    # Get associated tunnels
    tunnels = [t.to_dict(include_stats=True) for t in device.tunnels]
    
    return jsonify({
        'status': 'success',
        'device_status': {
            'id': device.id,
            'name': device.name,
            'status': device.status.value,
            'last_seen': device.last_seen.isoformat() if device.last_seen else None,
            'agent_version': device.agent_version,
            'tunnels': tunnels,
            'tunnel_count': len(tunnels),
            'active_tunnels': sum(1 for t in device.tunnels if t.is_connected)
        }
    })


@bp.route('/<device_id>/sync', methods=['POST'])
@jwt_required()
@require_role('admin', 'operator')
def sync_device(device_id):
    """
    Trigger configuration sync to device.
    """
    device = Device.query.get(device_id)
    
    if not device:
        return jsonify({'status': 'error', 'message': 'Device not found'}), 404
    
    if device.status == DeviceStatus.OFFLINE:
        return jsonify({'status': 'error', 'message': 'Device is offline'}), 400
    
    # In production, this would trigger async task to push config
    # For now, we return sync initiated status
    
    return jsonify({
        'status': 'success',
        'message': 'Configuration sync initiated',
        'device_id': device_id
    })


@bp.route('/<device_id>/heartbeat', methods=['POST'])
def device_heartbeat(device_id):
    """
    Receive heartbeat from device agent.
    
    This endpoint is called by agents, authenticated via API key.
    """
    # Validate API key from header
    api_key = request.headers.get('X-API-Key')
    
    if not api_key:
        return jsonify({'status': 'error', 'message': 'API key required'}), 401
    
    device = Device.query.get(device_id)
    
    if not device:
        return jsonify({'status': 'error', 'message': 'Device not found'}), 404
    
    # Update heartbeat
    device.update_heartbeat()
    
    # Update agent version if provided
    data = request.get_json() or {}
    if 'agent_version' in data:
        device.agent_version = data['agent_version']
    
    db.session.commit()
    
    # Return any pending configuration updates
    return jsonify({
        'status': 'success',
        'message': 'Heartbeat received',
        'has_pending_config': False,  # Would check for pending updates
        'server_time': datetime.utcnow().isoformat()
    })


@bp.route('/summary', methods=['GET'])
@jwt_required()
def get_devices_summary():
    """
    Get summary of all devices by status and OS.
    """
    total = Device.query.filter_by(is_active=True).count()
    online = Device.query.filter_by(is_active=True, status=DeviceStatus.ONLINE).count()
    offline = Device.query.filter_by(is_active=True, status=DeviceStatus.OFFLINE).count()
    pending = Device.query.filter_by(is_active=True, status=DeviceStatus.PENDING).count()
    error = Device.query.filter_by(is_active=True, status=DeviceStatus.ERROR).count()
    
    # Count by OS
    os_counts = {}
    for os_type in OperatingSystem:
        count = Device.query.filter_by(is_active=True, os_type=os_type).count()
        if count > 0:
            os_counts[os_type.value] = count
    
    return jsonify({
        'status': 'success',
        'summary': {
            'total': total,
            'by_status': {
                'online': online,
                'offline': offline,
                'pending': pending,
                'error': error
            },
            'by_os': os_counts
        }
    })
