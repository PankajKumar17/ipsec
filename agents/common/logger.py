"""
Logging Module

Centralized logging configuration for IPsec agents.
"""

import os
import sys
import logging
import logging.handlers
from typing import Optional
from datetime import datetime


class AgentLogger:
    """
    Centralized logging configuration for agents.
    """
    
    DEFAULT_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    DETAILED_FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s'
    
    def __init__(
        self,
        name: str = 'ipsec-agent',
        log_level: str = 'INFO',
        log_file: str = None,
        max_bytes: int = 10 * 1024 * 1024,  # 10MB
        backup_count: int = 5,
        console_output: bool = True,
        detailed_format: bool = False
    ):
        """
        Initialize logger.
        
        Args:
            name: Logger name
            log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
            log_file: Path to log file
            max_bytes: Maximum log file size before rotation
            backup_count: Number of backup files to keep
            console_output: Whether to log to console
            detailed_format: Use detailed format with file/line info
        """
        self.name = name
        self.log_level = getattr(logging, log_level.upper(), logging.INFO)
        self.log_file = log_file
        self.max_bytes = max_bytes
        self.backup_count = backup_count
        self.console_output = console_output
        
        self.log_format = self.DETAILED_FORMAT if detailed_format else self.DEFAULT_FORMAT
        self.formatter = logging.Formatter(self.log_format)
        
        self.logger = self._setup_logger()
    
    def _setup_logger(self) -> logging.Logger:
        """Configure and return logger instance."""
        logger = logging.getLogger(self.name)
        logger.setLevel(self.log_level)
        
        # Remove existing handlers
        logger.handlers = []
        
        # Console handler
        if self.console_output:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(self.log_level)
            console_handler.setFormatter(self.formatter)
            logger.addHandler(console_handler)
        
        # File handler with rotation
        if self.log_file:
            self._ensure_log_directory()
            file_handler = logging.handlers.RotatingFileHandler(
                self.log_file,
                maxBytes=self.max_bytes,
                backupCount=self.backup_count
            )
            file_handler.setLevel(self.log_level)
            file_handler.setFormatter(self.formatter)
            logger.addHandler(file_handler)
        
        return logger
    
    def _ensure_log_directory(self):
        """Ensure log directory exists."""
        if self.log_file:
            log_dir = os.path.dirname(self.log_file)
            if log_dir and not os.path.exists(log_dir):
                os.makedirs(log_dir, exist_ok=True)
    
    def get_logger(self) -> logging.Logger:
        """Get configured logger instance."""
        return self.logger
    
    def add_syslog_handler(
        self,
        address: str = '/dev/log',
        facility: int = logging.handlers.SysLogHandler.LOG_DAEMON
    ):
        """
        Add syslog handler for Linux/macOS.
        
        Args:
            address: Syslog address
            facility: Syslog facility
        """
        try:
            if sys.platform == 'win32':
                # Windows Event Log
                syslog_handler = logging.handlers.NTEventLogHandler(
                    appname=self.name
                )
            else:
                # Unix syslog
                syslog_handler = logging.handlers.SysLogHandler(
                    address=address,
                    facility=facility
                )
            
            syslog_handler.setLevel(self.log_level)
            syslog_handler.setFormatter(self.formatter)
            self.logger.addHandler(syslog_handler)
            
        except Exception as e:
            self.logger.warning(f"Failed to add syslog handler: {e}")


class OperationLogger:
    """
    Context manager for logging operations with timing.
    """
    
    def __init__(
        self,
        logger: logging.Logger,
        operation: str,
        level: int = logging.INFO
    ):
        """
        Initialize operation logger.
        
        Args:
            logger: Logger instance
            operation: Operation description
            level: Logging level
        """
        self.logger = logger
        self.operation = operation
        self.level = level
        self.start_time = None
    
    def __enter__(self):
        """Start operation logging."""
        self.start_time = datetime.now()
        self.logger.log(self.level, f"Starting: {self.operation}")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Complete operation logging."""
        elapsed = datetime.now() - self.start_time
        elapsed_ms = elapsed.total_seconds() * 1000
        
        if exc_type is None:
            self.logger.log(
                self.level,
                f"Completed: {self.operation} ({elapsed_ms:.2f}ms)"
            )
        else:
            self.logger.error(
                f"Failed: {self.operation} ({elapsed_ms:.2f}ms) - {exc_val}"
            )
        
        return False  # Don't suppress exceptions


def setup_logging(
    config,
    name: str = 'ipsec-agent'
) -> logging.Logger:
    """
    Setup logging from configuration.
    
    Args:
        config: AgentConfig instance
        name: Logger name
    
    Returns:
        Configured logger
    """
    log_config = config.get('logging', default={})
    
    agent_logger = AgentLogger(
        name=name,
        log_level=log_config.get('level', 'INFO'),
        log_file=log_config.get('file'),
        max_bytes=log_config.get('max_size', 10 * 1024 * 1024),
        backup_count=log_config.get('backup_count', 5),
        console_output=log_config.get('console', True),
        detailed_format=log_config.get('detailed', False)
    )
    
    # Add syslog if configured
    if log_config.get('syslog', False):
        agent_logger.add_syslog_handler()
    
    return agent_logger.get_logger()


def get_logger(name: str = None) -> logging.Logger:
    """
    Get a logger instance.
    
    Args:
        name: Logger name (defaults to root logger)
    
    Returns:
        Logger instance
    """
    return logging.getLogger(name or 'ipsec-agent')


class LogFilter(logging.Filter):
    """
    Custom log filter for sensitive data.
    """
    
    SENSITIVE_PATTERNS = [
        'password',
        'secret',
        'key',
        'token',
        'credential'
    ]
    
    def __init__(self, mask: str = '***'):
        """
        Initialize filter.
        
        Args:
            mask: String to use for masking
        """
        super().__init__()
        self.mask = mask
    
    def filter(self, record: logging.LogRecord) -> bool:
        """
        Filter log record.
        
        Args:
            record: Log record
        
        Returns:
            True to allow logging
        """
        # Mask sensitive data in log messages
        msg = str(record.msg)
        for pattern in self.SENSITIVE_PATTERNS:
            if pattern.lower() in msg.lower():
                # Simple masking - replace value after = or :
                import re
                msg = re.sub(
                    rf'({pattern})\s*[=:]\s*\S+',
                    rf'\1={self.mask}',
                    msg,
                    flags=re.IGNORECASE
                )
        record.msg = msg
        return True


class AuditLogger:
    """
    Specialized logger for security audit events.
    """
    
    def __init__(self, logger: logging.Logger):
        """
        Initialize audit logger.
        
        Args:
            logger: Base logger instance
        """
        self.logger = logger
    
    def log_event(
        self,
        event_type: str,
        action: str,
        result: str,
        details: dict = None
    ):
        """
        Log audit event.
        
        Args:
            event_type: Type of event
            action: Action performed
            result: Result (success/failure)
            details: Additional details
        """
        event = {
            'timestamp': datetime.utcnow().isoformat(),
            'type': event_type,
            'action': action,
            'result': result,
            'details': details or {}
        }
        
        # Log at INFO for success, WARNING for failures
        level = logging.INFO if result == 'success' else logging.WARNING
        self.logger.log(level, f"AUDIT: {event}")
    
    def log_policy_change(self, policy_id: str, action: str, success: bool):
        """Log policy change event."""
        self.log_event(
            'POLICY',
            action,
            'success' if success else 'failure',
            {'policy_id': policy_id}
        )
    
    def log_tunnel_event(self, tunnel_id: str, action: str, success: bool):
        """Log tunnel event."""
        self.log_event(
            'TUNNEL',
            action,
            'success' if success else 'failure',
            {'tunnel_id': tunnel_id}
        )
    
    def log_auth_event(self, user: str, action: str, success: bool, ip: str = None):
        """Log authentication event."""
        self.log_event(
            'AUTH',
            action,
            'success' if success else 'failure',
            {'user': user, 'ip': ip}
        )
    
    def log_certificate_event(self, cert_id: str, action: str, success: bool):
        """Log certificate event."""
        self.log_event(
            'CERTIFICATE',
            action,
            'success' if success else 'failure',
            {'certificate_id': cert_id}
        )
