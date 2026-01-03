"""
Notification Service

Handles sending alerts and notifications via email, Slack, etc.
"""

import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, Any, List, Optional
from datetime import datetime

import requests

logger = logging.getLogger(__name__)


class NotificationService:
    """
    Service for sending notifications and alerts.
    """
    
    def __init__(self, config: Dict[str, Any] = None):
        """
        Initialize Notification Service.
        
        Args:
            config: Notification configuration
        """
        self.config = config or {}
        
        # Email settings
        self.email_config = self.config.get('email', {})
        self.email_enabled = self.email_config.get('enabled', False)
        
        # Slack settings
        self.slack_config = self.config.get('slack', {})
        self.slack_enabled = self.slack_config.get('enabled', False)
        
        # Alert history (for deduplication)
        self._recent_alerts = {}
    
    def send_alert(
        self,
        level: str,
        title: str,
        message: str,
        resource_type: str = None,
        resource_id: str = None,
        details: Dict[str, Any] = None
    ) -> bool:
        """
        Send an alert notification.
        
        Args:
            level: Alert level (critical, warning, info)
            title: Alert title
            message: Alert message
            resource_type: Type of resource (device, tunnel, certificate)
            resource_id: Resource ID
            details: Additional details
        
        Returns:
            True if alert was sent successfully
        """
        # Check for duplicate alerts
        alert_key = f"{level}:{resource_type}:{resource_id}:{title}"
        if self._is_duplicate_alert(alert_key):
            logger.debug(f"Suppressing duplicate alert: {alert_key}")
            return False
        
        alert_data = {
            'level': level,
            'title': title,
            'message': message,
            'resource_type': resource_type,
            'resource_id': resource_id,
            'details': details or {},
            'timestamp': datetime.utcnow().isoformat()
        }
        
        success = True
        
        # Send email notification
        if self.email_enabled and level in ['critical', 'warning']:
            try:
                self._send_email_alert(alert_data)
            except Exception as e:
                logger.error(f"Failed to send email alert: {e}")
                success = False
        
        # Send Slack notification
        if self.slack_enabled:
            try:
                self._send_slack_alert(alert_data)
            except Exception as e:
                logger.error(f"Failed to send Slack alert: {e}")
                success = False
        
        # Record alert
        self._record_alert(alert_key)
        
        return success
    
    def _is_duplicate_alert(self, alert_key: str, cooldown_seconds: int = 300) -> bool:
        """
        Check if alert is a duplicate within cooldown period.
        
        Args:
            alert_key: Unique alert identifier
            cooldown_seconds: Cooldown period in seconds
        
        Returns:
            True if duplicate
        """
        if alert_key in self._recent_alerts:
            last_sent = self._recent_alerts[alert_key]
            if (datetime.utcnow() - last_sent).total_seconds() < cooldown_seconds:
                return True
        return False
    
    def _record_alert(self, alert_key: str) -> None:
        """Record alert timestamp for deduplication."""
        self._recent_alerts[alert_key] = datetime.utcnow()
        
        # Clean up old entries
        cutoff = datetime.utcnow()
        self._recent_alerts = {
            k: v for k, v in self._recent_alerts.items()
            if (cutoff - v).total_seconds() < 3600  # Keep for 1 hour
        }
    
    def _send_email_alert(self, alert_data: Dict[str, Any]) -> None:
        """
        Send alert via email.
        
        Args:
            alert_data: Alert information
        """
        smtp_server = self.email_config.get('smtp_server')
        smtp_port = self.email_config.get('smtp_port', 587)
        smtp_user = self.email_config.get('smtp_user')
        smtp_password = self.email_config.get('smtp_password')
        from_address = self.email_config.get('from_address')
        admin_emails = self.email_config.get('admin_emails', [])
        
        if not all([smtp_server, from_address, admin_emails]):
            logger.warning("Email configuration incomplete")
            return
        
        # Build email
        level = alert_data['level'].upper()
        subject = f"[{level}] IPsec Alert: {alert_data['title']}"
        
        html_body = f"""
        <html>
        <body>
            <h2 style="color: {'red' if level == 'CRITICAL' else 'orange' if level == 'WARNING' else 'blue'};">
                [{level}] {alert_data['title']}
            </h2>
            <p><strong>Message:</strong> {alert_data['message']}</p>
            <p><strong>Timestamp:</strong> {alert_data['timestamp']}</p>
            {'<p><strong>Resource:</strong> ' + alert_data['resource_type'] + ' (' + str(alert_data['resource_id']) + ')</p>' if alert_data['resource_type'] else ''}
            <hr>
            <p style="color: gray; font-size: 12px;">
                This is an automated alert from the Unified IPsec Solution.
            </p>
        </body>
        </html>
        """
        
        msg = MIMEMultipart('alternative')
        msg['Subject'] = subject
        msg['From'] = from_address
        msg['To'] = ', '.join(admin_emails)
        
        msg.attach(MIMEText(html_body, 'html'))
        
        # Send email
        with smtplib.SMTP(smtp_server, smtp_port) as server:
            if smtp_user and smtp_password:
                server.starttls()
                server.login(smtp_user, smtp_password)
            server.sendmail(from_address, admin_emails, msg.as_string())
        
        logger.info(f"Email alert sent: {subject}")
    
    def _send_slack_alert(self, alert_data: Dict[str, Any]) -> None:
        """
        Send alert via Slack webhook.
        
        Args:
            alert_data: Alert information
        """
        webhook_url = self.slack_config.get('webhook_url')
        channel = self.slack_config.get('channel', '#alerts')
        
        if not webhook_url:
            logger.warning("Slack webhook URL not configured")
            return
        
        level = alert_data['level']
        color = {
            'critical': '#dc3545',
            'warning': '#ffc107',
            'info': '#17a2b8'
        }.get(level, '#6c757d')
        
        # Build Slack message
        payload = {
            'channel': channel,
            'attachments': [{
                'color': color,
                'title': f"[{level.upper()}] {alert_data['title']}",
                'text': alert_data['message'],
                'fields': [
                    {
                        'title': 'Timestamp',
                        'value': alert_data['timestamp'],
                        'short': True
                    }
                ],
                'footer': 'Unified IPsec Solution'
            }]
        }
        
        if alert_data['resource_type']:
            payload['attachments'][0]['fields'].append({
                'title': 'Resource',
                'value': f"{alert_data['resource_type']} ({alert_data['resource_id']})",
                'short': True
            })
        
        response = requests.post(webhook_url, json=payload, timeout=10)
        response.raise_for_status()
        
        logger.info(f"Slack alert sent: {alert_data['title']}")
    
    def send_certificate_expiry_notification(
        self,
        certificate_info: Dict[str, Any]
    ) -> bool:
        """
        Send certificate expiry notification.
        
        Args:
            certificate_info: Certificate information
        
        Returns:
            True if notification sent
        """
        days_until_expiry = certificate_info.get('days_until_expiry', 0)
        common_name = certificate_info.get('common_name', 'Unknown')
        
        level = 'critical' if days_until_expiry <= 7 else 'warning'
        
        return self.send_alert(
            level=level,
            title=f"Certificate Expiring: {common_name}",
            message=f"Certificate '{common_name}' will expire in {days_until_expiry} days.",
            resource_type='certificate',
            resource_id=certificate_info.get('id'),
            details=certificate_info
        )
    
    def send_tunnel_status_notification(
        self,
        tunnel_info: Dict[str, Any],
        previous_state: str,
        current_state: str
    ) -> bool:
        """
        Send tunnel status change notification.
        
        Args:
            tunnel_info: Tunnel information
            previous_state: Previous state
            current_state: Current state
        
        Returns:
            True if notification sent
        """
        tunnel_name = tunnel_info.get('name', 'Unknown')
        
        # Determine alert level
        if current_state == 'error':
            level = 'critical'
            title = f"Tunnel Error: {tunnel_name}"
        elif current_state == 'disconnected':
            level = 'warning'
            title = f"Tunnel Disconnected: {tunnel_name}"
        elif current_state == 'established' and previous_state in ['error', 'disconnected']:
            level = 'info'
            title = f"Tunnel Recovered: {tunnel_name}"
        else:
            return False  # Don't notify for other transitions
        
        return self.send_alert(
            level=level,
            title=title,
            message=f"Tunnel '{tunnel_name}' changed from {previous_state} to {current_state}.",
            resource_type='tunnel',
            resource_id=tunnel_info.get('id'),
            details={
                'previous_state': previous_state,
                'current_state': current_state,
                **tunnel_info
            }
        )
    
    def send_device_status_notification(
        self,
        device_info: Dict[str, Any],
        previous_status: str,
        current_status: str
    ) -> bool:
        """
        Send device status change notification.
        
        Args:
            device_info: Device information
            previous_status: Previous status
            current_status: Current status
        
        Returns:
            True if notification sent
        """
        device_name = device_info.get('name', 'Unknown')
        
        if current_status == 'offline':
            level = 'warning'
            title = f"Device Offline: {device_name}"
        elif current_status == 'error':
            level = 'critical'
            title = f"Device Error: {device_name}"
        elif current_status == 'online' and previous_status in ['offline', 'error']:
            level = 'info'
            title = f"Device Online: {device_name}"
        else:
            return False
        
        return self.send_alert(
            level=level,
            title=title,
            message=f"Device '{device_name}' changed from {previous_status} to {current_status}.",
            resource_type='device',
            resource_id=device_info.get('id'),
            details={
                'previous_status': previous_status,
                'current_status': current_status,
                **device_info
            }
        )
