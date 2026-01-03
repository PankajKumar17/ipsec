"""
Policies API Endpoints
"""

from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity, get_jwt, verify_jwt_in_request
from jwt.exceptions import PyJWTError
from functools import wraps

from database import db
from models.policy import (
    Policy, PolicyRule, IPsecMode, EncryptionAlgorithm,
    IntegrityAlgorithm, AuthMethod, DHGroup, IKEVersion
)
from models.device import Device
from services.policy_translator import PolicyTranslator

bp = Blueprint('policies', __name__)


def jwt_or_api_key_required(fn):
    """Decorator that accepts either JWT token or API key authentication."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        # Try JWT first
        try:
            verify_jwt_in_request(optional=False)
            current_app.logger.debug(f"JWT auth successful for {request.endpoint}")
            return fn(*args, **kwargs)
        except Exception as jwt_error:
            current_app.logger.debug(f"JWT auth failed: {jwt_error}")
        
        # Try API key
        api_key = request.headers.get('X-API-Key')
        current_app.logger.debug(f"API key present: {bool(api_key)}, value: {api_key[:16] if api_key else None}...")
        if api_key:
            device = Device.query.filter_by(api_key_hash=api_key, is_active=True).first()
            current_app.logger.debug(f"Device found for API key: {device.id if device else None}")
            if device:
                # Store device info in request context for later use
                request.device_id = device.id
                return fn(*args, **kwargs)
        
        current_app.logger.warning(f"Authorization failed for {request.endpoint}")
        return jsonify({
            'status': 'error',
            'error': 'authorization_required',
            'message': 'Missing authorization token'
        }), 401
    return wrapper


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
def list_policies():
    """
    List all IPsec policies.
    
    Query Parameters:
        device_id: Filter by device ID (optional)
        active: Filter by active status (true/false)
        page: Page number
        per_page: Items per page
    """
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 20, type=int)
    active = request.args.get('active')
    device_id_param = request.args.get('device_id')
    
    # If authenticated via API key, use that device_id
    device_id = getattr(request, 'device_id', device_id_param)
    
    query = Policy.query
    
    if active is not None:
        query = query.filter_by(is_active=active.lower() == 'true')
    
    pagination = query.order_by(Policy.name).paginate(page=page, per_page=per_page)
    
    return jsonify({
        'status': 'success',
        'policies': [p.to_dict() for p in pagination.items],
        'total': pagination.total,
        'page': page,
        'per_page': per_page,
        'pages': pagination.pages
    })


@bp.route('', methods=['POST'])
@jwt_required()
@require_role('admin', 'operator')
def create_policy():
    """
    Create a new IPsec policy.
    
    Request Body:
        name: Policy name (required)
        description: Policy description
        mode: IPsec mode (esp_tunnel, esp_transport, etc.)
        ike_version: IKE version (1 or 2)
        ike_encryption: IKE encryption algorithm
        ike_integrity: IKE integrity algorithm
        ike_dh_group: DH group number
        esp_encryption: ESP encryption algorithm
        esp_integrity: ESP integrity algorithm
        auth_method: Authentication method
        rules: List of policy rules
    """
    data = request.get_json()
    
    if not data:
        return jsonify({'status': 'error', 'message': 'No data provided'}), 400
    
    if 'name' not in data:
        return jsonify({'status': 'error', 'message': 'Policy name is required'}), 400
    
    # Check if policy name exists
    if Policy.query.filter_by(name=data['name']).first():
        return jsonify({'status': 'error', 'message': 'Policy name already exists'}), 409
    
    try:
        # Parse enums
        mode = IPsecMode(data.get('mode', 'esp_tunnel'))
        ike_version = IKEVersion(data.get('ike_version', 2))
        ike_encryption = EncryptionAlgorithm(data.get('ike_encryption', 'aes256-gcm'))
        ike_integrity = IntegrityAlgorithm(data.get('ike_integrity', 'sha384'))
        ike_dh_group = DHGroup(data.get('ike_dh_group', 20))
        esp_encryption = EncryptionAlgorithm(data.get('esp_encryption', 'aes256-gcm'))
        esp_integrity = IntegrityAlgorithm(data.get('esp_integrity', 'sha256'))
        auth_method = AuthMethod(data.get('auth_method', 'certificate'))
    except ValueError as e:
        return jsonify({'status': 'error', 'message': f'Invalid enum value: {str(e)}'}), 400
    
    policy = Policy(
        name=data['name'],
        description=data.get('description'),
        mode=mode,
        ike_version=ike_version,
        ike_lifetime=data.get('ike_lifetime', 28800),
        ike_encryption=ike_encryption,
        ike_integrity=ike_integrity,
        ike_dh_group=ike_dh_group,
        esp_encryption=esp_encryption,
        esp_integrity=esp_integrity,
        esp_dh_group=DHGroup(data.get('esp_dh_group', 14)),
        esp_lifetime=data.get('esp_lifetime', 3600),
        auth_method=auth_method,
        psk_value=data.get('psk_value'),  # Should be encrypted
        dpd_enabled=data.get('dpd_enabled', True),
        dpd_delay=data.get('dpd_delay', 30),
        dpd_timeout=data.get('dpd_timeout', 150),
        encrypt_all_traffic=data.get('encrypt_all_traffic', False),
        created_by=get_jwt_identity()
    )
    
    db.session.add(policy)
    
    # Add rules if provided
    for rule_data in data.get('rules', []):
        rule = PolicyRule(
            policy_id=policy.id,
            name=rule_data.get('name', f'{policy.name}-rule'),
            description=rule_data.get('description'),
            priority=rule_data.get('priority', 100),
            local_subnet=rule_data.get('local_subnet'),
            remote_subnet=rule_data.get('remote_subnet'),
            local_port=rule_data.get('local_port'),
            remote_port=rule_data.get('remote_port'),
            protocol=rule_data.get('protocol', 'any'),
            remote_gateway=rule_data.get('remote_gateway'),
            remote_id=rule_data.get('remote_id'),
            tunnel_type=rule_data.get('tunnel_type', 'site-to-site'),
            action=rule_data.get('action', 'encrypt')
        )
        db.session.add(rule)
    
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Policy created successfully',
        'policy': policy.to_dict()
    }), 201


@bp.route('/<policy_id>', methods=['GET'])
@jwt_or_api_key_required
def get_policy(policy_id):
    """
    Get policy details by ID.
    """
    policy = Policy.query.get(policy_id)
    
    if not policy:
        return jsonify({'status': 'error', 'message': 'Policy not found'}), 404
    
    return jsonify({
        'status': 'success',
        'policy': policy.to_dict(include_rules=True)
    })


@bp.route('/<policy_id>', methods=['PUT'])
@jwt_required()
@require_role('admin', 'operator')
def update_policy(policy_id):
    """
    Update an existing policy.
    """
    policy = Policy.query.get(policy_id)
    
    if not policy:
        return jsonify({'status': 'error', 'message': 'Policy not found'}), 404
    
    data = request.get_json()
    
    if not data:
        return jsonify({'status': 'error', 'message': 'No data provided'}), 400
    
    # Update fields
    simple_fields = ['description', 'ike_lifetime', 'esp_lifetime', 
                     'dpd_enabled', 'dpd_delay', 'dpd_timeout', 
                     'encrypt_all_traffic', 'psk_value']
    
    for field in simple_fields:
        if field in data:
            setattr(policy, field, data[field])
    
    # Update enum fields
    enum_mappings = [
        ('mode', IPsecMode),
        ('ike_version', IKEVersion),
        ('ike_encryption', EncryptionAlgorithm),
        ('ike_integrity', IntegrityAlgorithm),
        ('ike_dh_group', DHGroup),
        ('esp_encryption', EncryptionAlgorithm),
        ('esp_integrity', IntegrityAlgorithm),
        ('esp_dh_group', DHGroup),
        ('auth_method', AuthMethod)
    ]
    
    for field, enum_class in enum_mappings:
        if field in data:
            try:
                setattr(policy, field, enum_class(data[field]))
            except ValueError:
                return jsonify({'status': 'error', 'message': f'Invalid value for {field}'}), 400
    
    policy.updated_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Policy updated successfully',
        'policy': policy.to_dict()
    })


@bp.route('/<policy_id>', methods=['DELETE'])
@jwt_required()
@require_role('admin')
def delete_policy(policy_id):
    """
    Delete a policy.
    """
    policy = Policy.query.get(policy_id)
    
    if not policy:
        return jsonify({'status': 'error', 'message': 'Policy not found'}), 404
    
    # Check if policy is in use
    from models.tunnel import Tunnel
    active_tunnels = Tunnel.query.filter_by(policy_id=policy_id, is_active=True).count()
    
    if active_tunnels > 0:
        return jsonify({
            'status': 'error', 
            'message': f'Policy is used by {active_tunnels} active tunnels'
        }), 400
    
    db.session.delete(policy)
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Policy deleted successfully'
    })


@bp.route('/<policy_id>/rules', methods=['POST'])
@jwt_required()
@require_role('admin', 'operator')
def add_policy_rule(policy_id):
    """
    Add a rule to an existing policy.
    """
    policy = Policy.query.get(policy_id)
    
    if not policy:
        return jsonify({'status': 'error', 'message': 'Policy not found'}), 404
    
    data = request.get_json()
    
    if not data or 'name' not in data:
        return jsonify({'status': 'error', 'message': 'Rule name is required'}), 400
    
    rule = PolicyRule(
        policy_id=policy_id,
        name=data['name'],
        description=data.get('description'),
        priority=data.get('priority', 100),
        local_subnet=data.get('local_subnet'),
        remote_subnet=data.get('remote_subnet'),
        local_port=data.get('local_port'),
        remote_port=data.get('remote_port'),
        protocol=data.get('protocol', 'any'),
        remote_gateway=data.get('remote_gateway'),
        remote_id=data.get('remote_id'),
        tunnel_type=data.get('tunnel_type', 'site-to-site'),
        action=data.get('action', 'encrypt')
    )
    
    db.session.add(rule)
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Rule added successfully',
        'rule': rule.to_dict()
    }), 201


@bp.route('/<policy_id>/rules/<rule_id>', methods=['DELETE'])
@jwt_required()
@require_role('admin', 'operator')
def delete_policy_rule(policy_id, rule_id):
    """
    Delete a rule from a policy.
    """
    rule = PolicyRule.query.filter_by(id=rule_id, policy_id=policy_id).first()
    
    if not rule:
        return jsonify({'status': 'error', 'message': 'Rule not found'}), 404
    
    db.session.delete(rule)
    db.session.commit()
    
    return jsonify({
        'status': 'success',
        'message': 'Rule deleted successfully'
    })


@bp.route('/<policy_id>/apply', methods=['POST'])
@jwt_required()
@require_role('admin', 'operator')
def apply_policy(policy_id):
    """
    Apply a policy to one or more devices.
    
    Request Body:
        device_ids: List of device IDs to apply policy to
    """
    policy = Policy.query.get(policy_id)
    
    if not policy:
        return jsonify({'status': 'error', 'message': 'Policy not found'}), 404
    
    data = request.get_json()
    device_ids = data.get('device_ids', [])
    
    if not device_ids:
        return jsonify({'status': 'error', 'message': 'No devices specified'}), 400
    
    from models.device import Device
    
    results = []
    for device_id in device_ids:
        device = Device.query.get(device_id)
        if device:
            # In production, trigger async task to push config
            results.append({
                'device_id': device_id,
                'device_name': device.name,
                'status': 'queued'
            })
        else:
            results.append({
                'device_id': device_id,
                'status': 'error',
                'message': 'Device not found'
            })
    
    return jsonify({
        'status': 'success',
        'message': 'Policy application queued',
        'results': results
    })


@bp.route('/translate', methods=['POST'])
@jwt_or_api_key_required
def translate_policy():
    """
    Translate a policy to OS-specific configuration format.
    
    Request Body:
        policy_id: Policy ID
        os_type: Target OS (windows, linux_debian, linux_rhel, macos)
        format: Output format (config, script)
    """
    data = request.get_json()
    
    policy_id = data.get('policy_id')
    os_type = data.get('os_type')
    output_format = data.get('format', 'config')
    
    if not policy_id or not os_type:
        return jsonify({'status': 'error', 'message': 'policy_id and os_type required'}), 400
    
    policy = Policy.query.get(policy_id)
    
    if not policy:
        return jsonify({'status': 'error', 'message': 'Policy not found'}), 404
    
    translator = PolicyTranslator()
    
    try:
        translated = translator.translate(policy, os_type, output_format)
        return jsonify({
            'status': 'success',
            'os_type': os_type,
            'format': output_format,
            'configuration': translated
        })
    except ValueError as e:
        return jsonify({'status': 'error', 'message': str(e)}), 400


@bp.route('/templates', methods=['GET'])
@jwt_required()
def list_policy_templates():
    """
    List available policy templates.
    """
    templates = [
        {
            'name': 'site-to-site',
            'description': 'Site-to-site VPN with strong encryption',
            'mode': 'esp_tunnel',
            'auth_method': 'certificate'
        },
        {
            'name': 'remote-access',
            'description': 'Remote access VPN for mobile users',
            'mode': 'esp_tunnel',
            'auth_method': 'eap'
        },
        {
            'name': 'host-to-host',
            'description': 'Direct host-to-host encrypted communication',
            'mode': 'esp_transport',
            'auth_method': 'certificate'
        },
        {
            'name': 'mesh-network',
            'description': 'Full mesh connectivity between all nodes',
            'mode': 'esp_tunnel',
            'auth_method': 'certificate'
        }
    ]
    
    return jsonify({
        'status': 'success',
        'templates': templates
    })
