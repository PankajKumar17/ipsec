"""
Common Agent Package

Shared code and utilities for all platform-specific IPsec agents.
"""

from .config import AgentConfig
from .api_client import APIClient, APIError, create_client_from_config
from .logger import (
    AgentLogger,
    OperationLogger,
    AuditLogger,
    LogFilter,
    setup_logging,
    get_logger
)
from .models import (
    TunnelStatus,
    ConnectionType,
    EncryptionAlgorithm,
    IntegrityAlgorithm,
    DHGroup,
    AuthMethod,
    NetworkSubnet,
    IKEProposal,
    ESPProposal,
    PeerConfig,
    LocalConfig,
    TrafficSelector,
    TunnelConfig,
    TunnelStats,
    Certificate,
    DeviceInfo,
    HealthStatus
)
from .utils import (
    get_platform,
    is_windows,
    is_linux,
    is_macos,
    get_hostname,
    get_fqdn,
    get_os_info,
    get_ip_addresses,
    get_mac_addresses,
    generate_device_id,
    run_command,
    run_command_elevated,
    is_admin,
    validate_ip_address,
    validate_cidr,
    calculate_checksum,
    file_checksum,
    ensure_directory,
    safe_write_file,
    parse_time_duration,
    format_bytes,
    format_duration,
    get_system_resources,
    retry_with_backoff,
    Singleton
)

__all__ = [
    # Config
    'AgentConfig',
    
    # API Client
    'APIClient',
    'APIError',
    'create_client_from_config',
    
    # Logging
    'AgentLogger',
    'OperationLogger',
    'AuditLogger',
    'LogFilter',
    'setup_logging',
    'get_logger',
    
    # Models
    'TunnelStatus',
    'ConnectionType',
    'EncryptionAlgorithm',
    'IntegrityAlgorithm',
    'DHGroup',
    'AuthMethod',
    'NetworkSubnet',
    'IKEProposal',
    'ESPProposal',
    'PeerConfig',
    'LocalConfig',
    'TrafficSelector',
    'TunnelConfig',
    'TunnelStats',
    'Certificate',
    'DeviceInfo',
    'HealthStatus',
    
    # Utils
    'get_platform',
    'is_windows',
    'is_linux',
    'is_macos',
    'get_hostname',
    'get_fqdn',
    'get_os_info',
    'get_ip_addresses',
    'get_mac_addresses',
    'generate_device_id',
    'run_command',
    'run_command_elevated',
    'is_admin',
    'validate_ip_address',
    'validate_cidr',
    'calculate_checksum',
    'file_checksum',
    'ensure_directory',
    'safe_write_file',
    'parse_time_duration',
    'format_bytes',
    'format_duration',
    'get_system_resources',
    'retry_with_backoff',
    'Singleton'
]
