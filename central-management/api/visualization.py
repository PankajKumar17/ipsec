"""
Real-time Monitoring and Visualization API Endpoints
"""

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from datetime import datetime, timedelta

from database import db
from models.tunnel import Tunnel, TunnelState, TunnelStatus
from models.device import Device, DeviceStatus
from models.policy import Policy
from sqlalchemy import desc

bp = Blueprint('visualization', __name__)


@bp.route('/dashboard/stats', methods=['GET'])
def get_dashboard_stats():
    """
    Get overall dashboard statistics.
    
    Returns:
        Summary statistics for dashboard
    """
    # Tunnel stats
    total_tunnels = Tunnel.query.count()
    active_tunnels = Tunnel.query.filter_by(ike_state=TunnelState.ESTABLISHED).count()
    down_tunnels = Tunnel.query.filter_by(ike_state=TunnelState.DISCONNECTED).count()
    establishing_tunnels = Tunnel.query.filter_by(ike_state=TunnelState.CONNECTING).count()
    
    # Device stats
    total_devices = Device.query.count()
    online_devices = Device.query.filter_by(status=DeviceStatus.ONLINE).count()
    offline_devices = Device.query.filter_by(status=DeviceStatus.OFFLINE).count()
    
    # Policy stats
    total_policies = Policy.query.count()
    active_policies = Policy.query.filter_by(is_active=True).count()
    
    # Get recent events (last hour)
    one_hour_ago = datetime.utcnow() - timedelta(hours=1)
    recent_tunnel_changes = Tunnel.query.filter(
        Tunnel.last_status_update >= one_hour_ago
    ).count()
    
    return jsonify({
        'status': 'success',
        'stats': {
            'tunnels': {
                'total': total_tunnels,
                'active': active_tunnels,
                'down': down_tunnels,
                'establishing': establishing_tunnels,
                'uptime_percentage': (active_tunnels / total_tunnels * 100) if total_tunnels > 0 else 0
            },
            'devices': {
                'total': total_devices,
                'online': online_devices,
                'offline': offline_devices
            },
            'policies': {
                'total': total_policies,
                'active': active_policies
            },
            'activity': {
                'recent_tunnel_changes': recent_tunnel_changes
            },
            'timestamp': datetime.utcnow().isoformat()
        }
    })


@bp.route('/tunnels/visualization', methods=['GET'])
def get_tunnel_visualization():
    """
    Get tunnel visualization data for network diagram.
    
    Returns:
        Nodes and edges for visualization
    """
    # Show all active tunnels regardless of state
    tunnels = Tunnel.query.filter_by(is_active=True).all()
    devices = Device.query.all()
    
    # Build nodes (devices)
    nodes = []
    for device in devices:
        nodes.append({
            'id': device.id,
            'label': device.hostname,
            'type': 'device',
            'os': device.os_type.value if device.os_type else 'unknown',
            'status': device.status.value if device.status else 'offline',
            'ip_address': device.ip_address,
            'tunnel_count': len([t for t in tunnels if t.device_id == device.id])
        })
    
    # Build edges (tunnels)
    edges = []
    for tunnel in tunnels:
        edges.append({
            'id': tunnel.id,
            'source': tunnel.device_id,
            'target': tunnel.remote_gateway,
            'label': tunnel.name,
            'ike_state': tunnel.ike_state.value if tunnel.ike_state else 'disconnected',
            'child_state': tunnel.child_state.value if tunnel.child_state else 'disconnected',
            'local_address': tunnel.local_address,
            'remote_subnet': tunnel.remote_subnet or 'N/A',
            'bytes_in': tunnel.bytes_in or 0,
            'bytes_out': tunnel.bytes_out or 0,
            'packets_in': tunnel.packets_in or 0,
            'packets_out': tunnel.packets_out or 0
        })
    
    return jsonify({
        'status': 'success',
        'graph': {
            'devices': nodes,
            'tunnels': edges
        },
        'timestamp': datetime.utcnow().isoformat()
    })


@bp.route('/tunnels/<tunnel_id>/metrics', methods=['GET'])
@jwt_required()
def get_tunnel_metrics(tunnel_id):
    """
    Get real-time metrics for a specific tunnel.
    
    Args:
        tunnel_id: Tunnel ID
    
    Query Parameters:
        time_range: Time range in seconds (default: 300 for 5 minutes)
        interval: Data point interval in seconds (default: 10)
    
    Returns:
        Time-series metrics data
    """
    tunnel = Tunnel.query.get(tunnel_id)
    if not tunnel:
        return jsonify({
            'status': 'error',
            'message': 'Tunnel not found'
        }), 404
    
    time_range = request.args.get('time_range', 300, type=int)
    interval = request.args.get('interval', 10, type=int)
    
    # In production, this would fetch from time-series database (Prometheus/InfluxDB)
    # For now, return current stats
    
    now = datetime.utcnow()
    
    # Fetch history from TunnelStatus
    start_time = now - timedelta(seconds=time_range)
    history = TunnelStatus.query.filter(
        TunnelStatus.tunnel_id == tunnel_id,
        TunnelStatus.recorded_at >= start_time
    ).order_by(TunnelStatus.recorded_at.asc()).all()
    
    bandwidth_history = []
    latency_history = []
    packet_loss_history = []
    
    # Calculate rates if we have enough data points
    if len(history) > 1:
        for i in range(1, len(history)):
            prev = history[i-1]
            curr = history[i]
            
            # Time difference in seconds
            time_diff = (curr.recorded_at - prev.recorded_at).total_seconds()
            if time_diff <= 0:
                continue
                
            # Bytes difference
            bytes_in_diff = max(0, curr.bytes_in - prev.bytes_in)
            bytes_out_diff = max(0, curr.bytes_out - prev.bytes_out)
            
            # Calculate Mbps (Bytes * 8 / 1,000,000 / seconds)
            rx_mbps = (bytes_in_diff * 8) / (1000000 * time_diff)
            tx_mbps = (bytes_out_diff * 8) / (1000000 * time_diff)
            
            bandwidth_history.append({
                'timestamp': curr.recorded_at.isoformat(),
                'rx': round(rx_mbps, 2),
                'tx': round(tx_mbps, 2)
            })
            
            if curr.latency_ms is not None:
                latency_history.append(curr.latency_ms)
                
            if curr.packet_loss_percent is not None:
                packet_loss_history.append(curr.packet_loss_percent)
    
    metrics = {
        'tunnel_id': tunnel_id,
        'time_range_seconds': time_range,
        'interval_seconds': interval,
        'current': {
            'status': tunnel.ike_state.value if tunnel.ike_state else 'disconnected',
            'bandwidth': {
                'bytes_in': tunnel.bytes_in or 0,
                'bytes_out': tunnel.bytes_out or 0,
                'packets_in': tunnel.packets_in or 0,
                'packets_out': tunnel.packets_out or 0
            },
            'performance': {
                'latency_ms': 0, # tunnel.latency_ms or 0,
                'packet_loss_percent': 0, # tunnel.packet_loss or 0,
                'jitter_ms': 0  # TODO: Add jitter tracking
            },
            'encryption': {
                'algorithm': tunnel.encryption_algorithm,
                'integrity': tunnel.integrity_algorithm,
                'dh_group': tunnel.dh_group
            }
        },
        'bandwidth_history': bandwidth_history,
        'latency_history': latency_history,
        'timestamp': now.isoformat()
    }
    
    return jsonify({
        'status': 'success',
        'metrics': metrics
    })


@bp.route('/tunnels/<tunnel_id>/traffic', methods=['GET'])
@jwt_required()
def get_tunnel_traffic(tunnel_id):
    """
    Get traffic statistics for a tunnel.
    
    Args:
        tunnel_id: Tunnel ID
    
    Returns:
        Traffic statistics
    """
    tunnel = Tunnel.query.get(tunnel_id)
    if not tunnel:
        return jsonify({
            'status': 'error',
            'message': 'Tunnel not found'
        }), 404
    
    # Calculate rates (would be from time-series data in production)
    uptime_seconds = tunnel.uptime or 1
    
    stats = {
        'tunnel_id': tunnel_id,
        'total': {
            'bytes_in': tunnel.bytes_in or 0,
            'bytes_out': tunnel.bytes_out or 0,
            'packets_in': tunnel.packets_in or 0,
            'packets_out': tunnel.packets_out or 0
        },
        'rates': {
            'bytes_per_second_in': (tunnel.bytes_in or 0) / uptime_seconds,
            'bytes_per_second_out': (tunnel.bytes_out or 0) / uptime_seconds,
            'packets_per_second_in': (tunnel.packets_in or 0) / uptime_seconds,
            'packets_per_second_out': (tunnel.packets_out or 0) / uptime_seconds
        },
        'uptime_seconds': uptime_seconds,
        'timestamp': datetime.utcnow().isoformat()
    }
    
    return jsonify({
        'status': 'success',
        'traffic': stats
    })


@bp.route('/system/health', methods=['GET'])
@jwt_required()
def get_system_health():
    """
    Get overall system health status.
    
    Returns:
        System health indicators
    """
    # Calculate health metrics
    total_tunnels = Tunnel.query.count()
    up_tunnels = Tunnel.query.filter_by(status=TunnelStatus.UP).count()
    total_devices = Device.query.count()
    online_devices = Device.query.filter_by(status=DeviceStatus.ONLINE).count()
    
    tunnel_health = (up_tunnels / total_tunnels) if total_tunnels > 0 else 1.0
    device_health = (online_devices / total_devices) if total_devices > 0 else 1.0
    
    # Overall health score (0-100)
    health_score = ((tunnel_health + device_health) / 2) * 100
    
    # Determine status
    if health_score >= 90:
        health_status = 'healthy'
    elif health_score >= 70:
        health_status = 'degraded'
    else:
        health_status = 'critical'
    
    return jsonify({
        'status': 'success',
        'health': {
            'status': health_status,
            'score': round(health_score, 2),
            'components': {
                'tunnels': {
                    'status': 'healthy' if tunnel_health >= 0.9 else 'degraded',
                    'uptime_percentage': round(tunnel_health * 100, 2)
                },
                'devices': {
                    'status': 'healthy' if device_health >= 0.9 else 'degraded',
                    'online_percentage': round(device_health * 100, 2)
                }
            },
            'timestamp': datetime.utcnow().isoformat()
        }
    })


@bp.route('/alerts', methods=['GET'])
@jwt_required()
def get_alerts():
    """
    Get active alerts and warnings.
    
    Query Parameters:
        severity: Filter by severity (critical, warning, info)
        limit: Maximum number of alerts to return
    
    Returns:
        List of active alerts
    """
    severity = request.args.get('severity')
    limit = request.args.get('limit', 50, type=int)
    
    alerts = []
    
    # Check for down tunnels
    down_tunnels = Tunnel.query.filter_by(status=TunnelStatus.DOWN).limit(limit).all()
    for tunnel in down_tunnels:
        alerts.append({
            'id': f"tunnel-down-{tunnel.id}",
            'type': 'tunnel_down',
            'severity': 'critical',
            'title': f"Tunnel {tunnel.name} is down",
            'description': f"Tunnel has been down since {tunnel.last_status_change}",
            'resource_id': tunnel.id,
            'resource_type': 'tunnel',
            'timestamp': tunnel.last_status_change.isoformat() if tunnel.last_status_change else None
        })
    
    # Check for offline devices
    offline_devices = Device.query.filter_by(status=DeviceStatus.OFFLINE).limit(limit).all()
    for device in offline_devices:
        alerts.append({
            'id': f"device-offline-{device.id}",
            'type': 'device_offline',
            'severity': 'warning',
            'title': f"Device {device.hostname} is offline",
            'description': f"Device has not reported since {device.last_seen}",
            'resource_id': device.id,
            'resource_type': 'device',
            'timestamp': device.last_seen.isoformat() if device.last_seen else None
        })
    
    # Filter by severity if specified
    if severity:
        alerts = [a for a in alerts if a['severity'] == severity]
    
    # Sort by timestamp (most recent first)
    alerts.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
    
    return jsonify({
        'status': 'success',
        'alerts': alerts[:limit],
        'total': len(alerts)
    })
