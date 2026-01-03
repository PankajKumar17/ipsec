"""
Monitoring API Endpoints
"""

from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt

from database import db
from models.device import Device, DeviceStatus
from models.tunnel import Tunnel, TunnelStatus, TunnelState
from models.certificate import Certificate, CertificateStatus

bp = Blueprint('monitoring', __name__)


@bp.route('/dashboard', methods=['GET'])
@jwt_required()
def get_dashboard():
    """
    Get dashboard overview data.
    """
    # Device stats
    total_devices = Device.query.filter_by(is_active=True).count()
    online_devices = Device.query.filter_by(is_active=True, status=DeviceStatus.ONLINE).count()
    
    # Tunnel stats
    total_tunnels = Tunnel.query.filter_by(is_active=True).count()
    established_tunnels = Tunnel.query.filter_by(
        is_active=True, 
        child_state=TunnelState.ESTABLISHED
    ).count()
    
    # Certificate stats
    total_certs = Certificate.query.count()
    expiring_certs = len(Certificate.get_expiring_certificates(30))
    
    # Recent events (last 24 hours)
    yesterday = datetime.utcnow() - timedelta(hours=24)
    recent_status_changes = TunnelStatus.query.filter(
        TunnelStatus.recorded_at >= yesterday
    ).count()
    
    # Traffic summary
    from sqlalchemy import func
    traffic = db.session.query(
        func.sum(Tunnel.bytes_in),
        func.sum(Tunnel.bytes_out)
    ).filter(Tunnel.is_active == True).first()
    
    return jsonify({
        'status': 'success',
        'dashboard': {
            'devices': {
                'total': total_devices,
                'online': online_devices,
                'offline': total_devices - online_devices,
                'health_percent': round((online_devices / total_devices * 100) if total_devices > 0 else 0, 1)
            },
            'tunnels': {
                'total': total_tunnels,
                'established': established_tunnels,
                'health_percent': round((established_tunnels / total_tunnels * 100) if total_tunnels > 0 else 0, 1)
            },
            'certificates': {
                'total': total_certs,
                'expiring_soon': expiring_certs
            },
            'traffic': {
                'bytes_in': traffic[0] or 0,
                'bytes_out': traffic[1] or 0,
                'total_gb': round(((traffic[0] or 0) + (traffic[1] or 0)) / (1024**3), 2)
            },
            'events_24h': recent_status_changes,
            'timestamp': datetime.utcnow().isoformat()
        }
    })


@bp.route('/alerts', methods=['GET'])
@jwt_required()
def get_alerts():
    """
    Get active alerts.
    
    Query Parameters:
        severity: Filter by severity (critical, warning, info)
        limit: Maximum number of alerts
    """
    limit = request.args.get('limit', 50, type=int)
    severity = request.args.get('severity')
    
    alerts = []
    
    # Check for offline devices
    offline_devices = Device.query.filter_by(
        is_active=True, 
        status=DeviceStatus.OFFLINE
    ).all()
    
    for device in offline_devices:
        alerts.append({
            'type': 'device_offline',
            'severity': 'warning',
            'title': f'Device offline: {device.name}',
            'message': f'Device {device.name} has been offline since {device.last_seen}',
            'resource_id': device.id,
            'resource_type': 'device',
            'timestamp': device.last_seen.isoformat() if device.last_seen else None
        })
    
    # Check for failed tunnels
    failed_tunnels = Tunnel.query.filter(
        Tunnel.is_active == True,
        Tunnel.child_state.in_([TunnelState.ERROR, TunnelState.DISCONNECTED])
    ).all()
    
    for tunnel in failed_tunnels:
        alerts.append({
            'type': 'tunnel_down',
            'severity': 'critical' if tunnel.child_state == TunnelState.ERROR else 'warning',
            'title': f'Tunnel down: {tunnel.name}',
            'message': tunnel.last_error or f'Tunnel {tunnel.name} is not established',
            'resource_id': tunnel.id,
            'resource_type': 'tunnel',
            'timestamp': tunnel.last_status_update.isoformat() if tunnel.last_status_update else None
        })
    
    # Check for expiring certificates
    expiring_certs = Certificate.get_expiring_certificates(30)
    
    for cert in expiring_certs:
        days_left = cert.days_until_expiry
        alerts.append({
            'type': 'certificate_expiring',
            'severity': 'critical' if days_left <= 7 else 'warning',
            'title': f'Certificate expiring: {cert.common_name}',
            'message': f'Certificate expires in {days_left} days',
            'resource_id': cert.id,
            'resource_type': 'certificate',
            'timestamp': datetime.utcnow().isoformat()
        })
    
    # Filter by severity if specified
    if severity:
        alerts = [a for a in alerts if a['severity'] == severity]
    
    # Sort by severity and limit
    severity_order = {'critical': 0, 'warning': 1, 'info': 2}
    alerts.sort(key=lambda x: severity_order.get(x['severity'], 3))
    alerts = alerts[:limit]
    
    return jsonify({
        'status': 'success',
        'alerts': alerts,
        'count': len(alerts)
    })


@bp.route('/metrics', methods=['GET'])
@jwt_required()
def get_metrics():
    """
    Get performance metrics.
    
    Query Parameters:
        device_id: Filter by device
        tunnel_id: Filter by tunnel
        period: Time period (1h, 6h, 24h, 7d)
    """
    device_id = request.args.get('device_id')
    tunnel_id = request.args.get('tunnel_id')
    period = request.args.get('period', '24h')
    
    # Parse time period
    period_map = {
        '1h': timedelta(hours=1),
        '6h': timedelta(hours=6),
        '24h': timedelta(hours=24),
        '7d': timedelta(days=7)
    }
    delta = period_map.get(period, timedelta(hours=24))
    start_time = datetime.utcnow() - delta
    
    # Query tunnel status history
    query = TunnelStatus.query.filter(TunnelStatus.recorded_at >= start_time)
    
    if tunnel_id:
        query = query.filter_by(tunnel_id=tunnel_id)
    
    if device_id:
        # Get tunnels for device
        device_tunnels = Tunnel.query.filter_by(device_id=device_id).all()
        tunnel_ids = [t.id for t in device_tunnels]
        query = query.filter(TunnelStatus.tunnel_id.in_(tunnel_ids))
    
    statuses = query.order_by(TunnelStatus.recorded_at).all()
    
    # Aggregate metrics
    metrics = {
        'throughput': [],
        'latency': [],
        'packet_loss': []
    }
    
    for status in statuses:
        timestamp = status.recorded_at.isoformat()
        metrics['throughput'].append({
            'timestamp': timestamp,
            'bytes_in': status.bytes_in,
            'bytes_out': status.bytes_out
        })
        if status.latency_ms is not None:
            metrics['latency'].append({
                'timestamp': timestamp,
                'value': status.latency_ms
            })
        if status.packet_loss_percent is not None:
            metrics['packet_loss'].append({
                'timestamp': timestamp,
                'value': status.packet_loss_percent
            })
    
    return jsonify({
        'status': 'success',
        'period': period,
        'metrics': metrics
    })


@bp.route('/logs', methods=['GET'])
@jwt_required()
def get_logs():
    """
    Get system logs.
    
    Query Parameters:
        level: Log level (info, warning, error)
        source: Log source (device, tunnel, certificate, system)
        limit: Maximum number of logs
        offset: Pagination offset
    """
    level = request.args.get('level')
    source = request.args.get('source')
    limit = request.args.get('limit', 100, type=int)
    offset = request.args.get('offset', 0, type=int)
    
    # In production, this would query a logging service or database
    # For now, return sample log entries
    logs = []
    
    # Get recent tunnel state changes as log entries
    recent_statuses = TunnelStatus.query.order_by(
        TunnelStatus.recorded_at.desc()
    ).limit(limit).offset(offset).all()
    
    for status in recent_statuses:
        log_level = 'error' if status.error_message else 'info'
        if level and log_level != level:
            continue
        if source and source != 'tunnel':
            continue
            
        logs.append({
            'timestamp': status.recorded_at.isoformat(),
            'level': log_level,
            'source': 'tunnel',
            'message': status.error_message or f'Tunnel state: {status.child_state.value if status.child_state else "unknown"}',
            'resource_id': status.tunnel_id
        })
    
    return jsonify({
        'status': 'success',
        'logs': logs,
        'count': len(logs),
        'limit': limit,
        'offset': offset
    })


@bp.route('/health', methods=['GET'])
def health_check():
    """
    System health check endpoint.
    """
    try:
        # Check database connection
        db.session.execute(db.text('SELECT 1'))
        db_status = 'healthy'
    except Exception as e:
        db_status = f'unhealthy: {str(e)}'
    
    return jsonify({
        'status': 'success',
        'health': {
            'api': 'healthy',
            'database': db_status,
            'timestamp': datetime.utcnow().isoformat()
        }
    })


@bp.route('/prometheus', methods=['GET'])
def prometheus_metrics():
    """
    Prometheus-compatible metrics endpoint.
    """
    # Generate Prometheus format metrics
    metrics = []
    
    # Device metrics
    total_devices = Device.query.filter_by(is_active=True).count()
    online_devices = Device.query.filter_by(is_active=True, status=DeviceStatus.ONLINE).count()
    
    metrics.append(f'ipsec_devices_total {total_devices}')
    metrics.append(f'ipsec_devices_online {online_devices}')
    
    # Tunnel metrics
    total_tunnels = Tunnel.query.filter_by(is_active=True).count()
    established_tunnels = Tunnel.query.filter_by(
        is_active=True, 
        child_state=TunnelState.ESTABLISHED
    ).count()
    
    metrics.append(f'ipsec_tunnels_total {total_tunnels}')
    metrics.append(f'ipsec_tunnels_established {established_tunnels}')
    
    # Traffic metrics
    from sqlalchemy import func
    traffic = db.session.query(
        func.sum(Tunnel.bytes_in),
        func.sum(Tunnel.bytes_out)
    ).first()
    
    metrics.append(f'ipsec_traffic_bytes_in_total {traffic[0] or 0}')
    metrics.append(f'ipsec_traffic_bytes_out_total {traffic[1] or 0}')
    
    # Certificate metrics
    total_certs = Certificate.query.filter_by(status=CertificateStatus.ACTIVE).count()
    expiring_certs = len(Certificate.get_expiring_certificates(30))
    
    metrics.append(f'ipsec_certificates_active {total_certs}')
    metrics.append(f'ipsec_certificates_expiring_30d {expiring_certs}')
    
    return '\n'.join(metrics), 200, {'Content-Type': 'text/plain'}
