"""
Monitoring Service

Handles real-time monitoring, health checks, and performance metrics
collection for IPsec tunnels and devices.
"""

import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

from database import db
from models.device import Device, DeviceStatus
from models.tunnel import Tunnel, TunnelStatus, TunnelState
from models.certificate import Certificate
from services.notification_service import NotificationService

logger = logging.getLogger(__name__)


class MonitoringService:
    """
    Service for monitoring IPsec infrastructure health.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize Monitoring Service.
        
        Args:
            config: Monitoring configuration
        """
        self.config = config or {}
        self.notification_service = NotificationService(self.config.get('notifications', {}))
        
        # Thresholds
        self.tunnel_down_threshold = self.config.get('alert_thresholds', {}).get('tunnel_down_seconds', 60)
        self.cert_expiry_threshold = self.config.get('alert_thresholds', {}).get('certificate_expiry_days', 30)
        self.failed_auth_threshold = self.config.get('alert_thresholds', {}).get('failed_auth_attempts', 5)
    
    def check_all_tunnels(self) -> Dict[str, Any]:
        """
        Check health of all active tunnels.
        
        Returns:
            Summary of tunnel health status
        """
        logger.info("Running tunnel health check")
        
        tunnels = Tunnel.query.filter_by(is_active=True).all()
        results = {
            'total': len(tunnels),
            'healthy': 0,
            'warning': 0,
            'critical': 0,
            'issues': []
        }
        
        for tunnel in tunnels:
            status = self._check_tunnel_health(tunnel)
            
            if status['status'] == 'healthy':
                results['healthy'] += 1
            elif status['status'] == 'warning':
                results['warning'] += 1
                results['issues'].append(status)
            else:
                results['critical'] += 1
                results['issues'].append(status)
                
                # Send alert for critical issues
                self.notification_service.send_alert(
                    level='critical',
                    title=f"Tunnel Critical: {tunnel.name}",
                    message=status.get('message', 'Tunnel health check failed'),
                    resource_type='tunnel',
                    resource_id=tunnel.id
                )
        
        logger.info(f"Tunnel health check complete: {results['healthy']}/{results['total']} healthy")
        return results
    
    def _check_tunnel_health(self, tunnel: Tunnel) -> Dict[str, Any]:
        """
        Check health of a single tunnel.
        
        Args:
            tunnel: Tunnel to check
        
        Returns:
            Health status dictionary
        """
        status = {
            'tunnel_id': tunnel.id,
            'tunnel_name': tunnel.name,
            'status': 'healthy',
            'checks': []
        }
        
        # Check tunnel state
        if tunnel.child_state == TunnelState.ERROR:
            status['status'] = 'critical'
            status['message'] = f"Tunnel in error state: {tunnel.last_error}"
            status['checks'].append({
                'check': 'state',
                'result': 'failed',
                'details': tunnel.last_error
            })
        elif tunnel.child_state == TunnelState.DISCONNECTED:
            # Check how long it's been disconnected
            if tunnel.last_status_update:
                down_duration = (datetime.utcnow() - tunnel.last_status_update).total_seconds()
                if down_duration > self.tunnel_down_threshold:
                    status['status'] = 'critical'
                    status['message'] = f"Tunnel disconnected for {int(down_duration)}s"
                else:
                    status['status'] = 'warning'
                    status['message'] = "Tunnel recently disconnected"
            else:
                status['status'] = 'warning'
                status['message'] = "Tunnel disconnected"
            
            status['checks'].append({
                'check': 'connectivity',
                'result': 'failed'
            })
        elif tunnel.child_state == TunnelState.ESTABLISHED:
            status['checks'].append({
                'check': 'connectivity',
                'result': 'passed'
            })
        
        # Check for high error count
        if tunnel.error_count > 10:
            if status['status'] == 'healthy':
                status['status'] = 'warning'
            status['checks'].append({
                'check': 'error_rate',
                'result': 'warning',
                'details': f'{tunnel.error_count} errors recorded'
            })
        
        return status
    
    def sync_device_status(self) -> Dict[str, Any]:
        """
        Sync status of all devices based on heartbeat.
        
        Returns:
            Summary of device status changes
        """
        logger.info("Syncing device status")
        
        devices = Device.query.filter_by(is_active=True).all()
        now = datetime.utcnow()
        offline_threshold = timedelta(minutes=5)
        
        results = {
            'total': len(devices),
            'online': 0,
            'offline': 0,
            'status_changes': []
        }
        
        for device in devices:
            previous_status = device.status
            
            if device.last_seen:
                time_since_heartbeat = now - device.last_seen
                
                if time_since_heartbeat > offline_threshold:
                    if device.status != DeviceStatus.OFFLINE:
                        device.status = DeviceStatus.OFFLINE
                        results['status_changes'].append({
                            'device_id': device.id,
                            'device_name': device.name,
                            'previous': previous_status.value,
                            'current': 'offline'
                        })
                        
                        # Send notification
                        self.notification_service.send_alert(
                            level='warning',
                            title=f"Device Offline: {device.name}",
                            message=f"Device has not sent heartbeat since {device.last_seen}",
                            resource_type='device',
                            resource_id=device.id
                        )
                    
                    results['offline'] += 1
                else:
                    results['online'] += 1
            else:
                # Never seen - keep as pending
                if device.status == DeviceStatus.PENDING:
                    results['offline'] += 1
                else:
                    results['online'] += 1
        
        db.session.commit()
        
        logger.info(f"Device sync complete: {results['online']}/{results['total']} online")
        return results
    
    def check_certificate_expiry(self) -> Dict[str, Any]:
        """
        Check for expiring certificates.
        
        Returns:
            Summary of expiring certificates
        """
        logger.info("Checking certificate expiry")
        
        expiring_soon = Certificate.get_expiring_certificates(self.cert_expiry_threshold)
        expiring_critical = Certificate.get_expiring_certificates(7)
        
        results = {
            'expiring_soon': len(expiring_soon),
            'expiring_critical': len(expiring_critical),
            'certificates': []
        }
        
        for cert in expiring_critical:
            results['certificates'].append({
                'id': cert.id,
                'common_name': cert.common_name,
                'days_until_expiry': cert.days_until_expiry,
                'not_after': cert.not_after.isoformat() if cert.not_after else None
            })
            
            # Send critical alert
            self.notification_service.send_alert(
                level='critical',
                title=f"Certificate Expiring: {cert.common_name}",
                message=f"Certificate expires in {cert.days_until_expiry} days",
                resource_type='certificate',
                resource_id=cert.id
            )
        
        # Warning for others
        for cert in expiring_soon:
            if cert not in expiring_critical:
                self.notification_service.send_alert(
                    level='warning',
                    title=f"Certificate Expiring Soon: {cert.common_name}",
                    message=f"Certificate expires in {cert.days_until_expiry} days",
                    resource_type='certificate',
                    resource_id=cert.id
                )
        
        logger.info(f"Certificate check complete: {len(expiring_critical)} critical, {len(expiring_soon)} warning")
        return results
    
    def get_system_metrics(self) -> Dict[str, Any]:
        """
        Get current system metrics.
        
        Returns:
            Dictionary of system metrics
        """
        from sqlalchemy import func
        
        # Device metrics
        total_devices = Device.query.filter_by(is_active=True).count()
        online_devices = Device.query.filter_by(
            is_active=True, 
            status=DeviceStatus.ONLINE
        ).count()
        
        # Tunnel metrics
        total_tunnels = Tunnel.query.filter_by(is_active=True).count()
        established_tunnels = Tunnel.query.filter_by(
            is_active=True,
            child_state=TunnelState.ESTABLISHED
        ).count()
        
        # Traffic metrics
        traffic_stats = db.session.query(
            func.sum(Tunnel.bytes_in),
            func.sum(Tunnel.bytes_out),
            func.sum(Tunnel.packets_in),
            func.sum(Tunnel.packets_out)
        ).filter(Tunnel.is_active == True).first()
        
        # Certificate metrics
        active_certs = Certificate.query.filter_by(status='active').count()
        expiring_certs = len(Certificate.get_expiring_certificates(30))
        
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'devices': {
                'total': total_devices,
                'online': online_devices,
                'offline': total_devices - online_devices,
                'availability_percent': round((online_devices / total_devices * 100) if total_devices else 0, 2)
            },
            'tunnels': {
                'total': total_tunnels,
                'established': established_tunnels,
                'down': total_tunnels - established_tunnels,
                'availability_percent': round((established_tunnels / total_tunnels * 100) if total_tunnels else 0, 2)
            },
            'traffic': {
                'bytes_in': traffic_stats[0] or 0,
                'bytes_out': traffic_stats[1] or 0,
                'packets_in': traffic_stats[2] or 0,
                'packets_out': traffic_stats[3] or 0
            },
            'certificates': {
                'active': active_certs,
                'expiring_30d': expiring_certs
            }
        }
    
    def record_tunnel_metrics(
        self,
        tunnel_id: str,
        metrics: Dict[str, Any]
    ) -> None:
        """
        Record metrics for a tunnel.
        
        Args:
            tunnel_id: Tunnel ID
            metrics: Metrics dictionary
        """
        tunnel = Tunnel.query.get(tunnel_id)
        
        if not tunnel:
            logger.warning(f"Tunnel not found: {tunnel_id}")
            return
        
        # Update tunnel stats
        if 'bytes_in' in metrics:
            tunnel.bytes_in += metrics['bytes_in']
        if 'bytes_out' in metrics:
            tunnel.bytes_out += metrics['bytes_out']
        if 'packets_in' in metrics:
            tunnel.packets_in += metrics['packets_in']
        if 'packets_out' in metrics:
            tunnel.packets_out += metrics['packets_out']
        
        # Record status snapshot
        status = TunnelStatus(
            tunnel_id=tunnel_id,
            ike_state=tunnel.ike_state,
            child_state=tunnel.child_state,
            bytes_in=metrics.get('bytes_in', 0),
            bytes_out=metrics.get('bytes_out', 0),
            packets_in=metrics.get('packets_in', 0),
            packets_out=metrics.get('packets_out', 0),
            latency_ms=metrics.get('latency_ms'),
            packet_loss_percent=metrics.get('packet_loss_percent')
        )
        
        db.session.add(status)
        tunnel.last_status_update = datetime.utcnow()
        db.session.commit()


# Celery tasks (if using Celery)
def check_all_tunnels_task():
    """Celery task to check all tunnels."""
    from flask import current_app
    config = current_app.config.get('IPSEC_CONFIG', {})
    service = MonitoringService(config.get('monitoring', {}))
    return service.check_all_tunnels()


def sync_device_status_task():
    """Celery task to sync device status."""
    from flask import current_app
    config = current_app.config.get('IPSEC_CONFIG', {})
    service = MonitoringService(config.get('monitoring', {}))
    return service.sync_device_status()


def check_certificate_expiry_task():
    """Celery task to check certificate expiry."""
    from flask import current_app
    config = current_app.config.get('IPSEC_CONFIG', {})
    service = MonitoringService(config.get('monitoring', {}))
    return service.check_certificate_expiry()
