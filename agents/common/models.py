"""
Agent Data Models

Shared data models for IPsec agent components.
"""

from enum import Enum
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from datetime import datetime


class TunnelStatus(Enum):
    """Tunnel status enumeration."""
    DOWN = 'down'
    ESTABLISHING = 'establishing'
    UP = 'up'
    REKEYING = 'rekeying'
    ERROR = 'error'
    UNKNOWN = 'unknown'


class ConnectionType(Enum):
    """IPsec connection type."""
    SITE_TO_SITE = 'site-to-site'
    REMOTE_ACCESS = 'remote-access'
    HOST_TO_HOST = 'host-to-host'


class IPsecMode(Enum):
    """IPsec operation modes."""
    ESP_TUNNEL = 'esp-tunnel'
    ESP_TRANSPORT = 'esp-transport'
    AH_TUNNEL = 'ah-tunnel'
    AH_TRANSPORT = 'ah-transport'
    ESP_AH_TUNNEL = 'esp-ah-tunnel'
    ESP_AH_TRANSPORT = 'esp-ah-transport'


class EncryptionAlgorithm(Enum):
    """Supported encryption algorithms."""
    AES_128_CBC = 'aes128-cbc'
    AES_256_CBC = 'aes256-cbc'
    AES_128_GCM = 'aes128-gcm'
    AES_256_GCM = 'aes256-gcm'
    CHACHA20_POLY1305 = 'chacha20poly1305'


class IntegrityAlgorithm(Enum):
    """Supported integrity algorithms."""
    SHA256 = 'sha256'
    SHA384 = 'sha384'
    SHA512 = 'sha512'
    AES_XCBC = 'aes-xcbc'


class DHGroup(Enum):
    """Diffie-Hellman groups."""
    DH14 = 14
    DH15 = 15
    DH16 = 16
    DH19 = 19  # ECP-256
    DH20 = 20  # ECP-384
    DH21 = 21  # ECP-521


class AuthMethod(Enum):
    """Authentication methods."""
    PSK = 'psk'
    CERTIFICATE = 'certificate'
    EAP = 'eap'


@dataclass
class NetworkSubnet:
    """Network subnet definition."""
    network: str
    prefix_length: int
    
    def __str__(self) -> str:
        return f"{self.network}/{self.prefix_length}"
    
    @classmethod
    def from_cidr(cls, cidr: str) -> 'NetworkSubnet':
        """Create from CIDR notation."""
        parts = cidr.split('/')
        return cls(
            network=parts[0],
            prefix_length=int(parts[1]) if len(parts) > 1 else 32
        )


@dataclass
class IKEProposal:
    """IKE (Phase 1) proposal."""
    encryption: EncryptionAlgorithm = EncryptionAlgorithm.AES_256_GCM
    integrity: IntegrityAlgorithm = IntegrityAlgorithm.SHA256
    dh_group: DHGroup = DHGroup.DH19
    lifetime: int = 86400  # seconds
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'encryption': self.encryption.value,
            'integrity': self.integrity.value,
            'dh_group': self.dh_group.value,
            'lifetime': self.lifetime
        }


@dataclass
class ESPProposal:
    """ESP (Phase 2) proposal."""
    encryption: EncryptionAlgorithm = EncryptionAlgorithm.AES_256_GCM
    integrity: IntegrityAlgorithm = IntegrityAlgorithm.SHA256
    dh_group: Optional[DHGroup] = DHGroup.DH19
    lifetime: int = 3600  # seconds
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'encryption': self.encryption.value,
            'integrity': self.integrity.value,
            'dh_group': self.dh_group.value if self.dh_group else None,
            'lifetime': self.lifetime
        }


@dataclass
class PeerConfig:
    """Remote peer configuration."""
    identifier: str
    address: str
    port: int = 500
    nat_t_port: int = 4500
    auth_method: AuthMethod = AuthMethod.CERTIFICATE
    psk: Optional[str] = None
    certificate_cn: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'identifier': self.identifier,
            'address': self.address,
            'port': self.port,
            'nat_t_port': self.nat_t_port,
            'auth_method': self.auth_method.value,
            'certificate_cn': self.certificate_cn
        }


@dataclass
class LocalConfig:
    """Local configuration."""
    identifier: str
    address: str = '0.0.0.0'
    port: int = 500
    nat_t_port: int = 4500
    certificate_cn: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'identifier': self.identifier,
            'address': self.address,
            'port': self.port,
            'nat_t_port': self.nat_t_port,
            'certificate_cn': self.certificate_cn
        }


@dataclass
class TrafficSelector:
    """Traffic selector for IPsec policy."""
    local_subnets: List[NetworkSubnet] = field(default_factory=list)
    remote_subnets: List[NetworkSubnet] = field(default_factory=list)
    protocol: str = 'any'
    local_port: Optional[int] = None
    remote_port: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'local_subnets': [str(s) for s in self.local_subnets],
            'remote_subnets': [str(s) for s in self.remote_subnets],
            'protocol': self.protocol,
            'local_port': self.local_port,
            'remote_port': self.remote_port
        }


@dataclass
class TunnelConfig:
    """Complete tunnel configuration."""
    id: str
    name: str
    type: ConnectionType
    local: LocalConfig
    peer: PeerConfig
    ike_proposal: IKEProposal
    esp_proposal: ESPProposal
    traffic_selectors: List[TrafficSelector] = field(default_factory=list)
    dpd_interval: int = 30
    dpd_timeout: int = 120
    reauth_time: int = 0
    rekey_time: int = 0
    mobike: bool = True
    enabled: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'name': self.name,
            'type': self.type.value,
            'local': self.local.to_dict(),
            'peer': self.peer.to_dict(),
            'ike_proposal': self.ike_proposal.to_dict(),
            'esp_proposal': self.esp_proposal.to_dict(),
            'traffic_selectors': [ts.to_dict() for ts in self.traffic_selectors],
            'dpd_interval': self.dpd_interval,
            'dpd_timeout': self.dpd_timeout,
            'reauth_time': self.reauth_time,
            'rekey_time': self.rekey_time,
            'mobike': self.mobike,
            'enabled': self.enabled
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'TunnelConfig':
        """Create tunnel config from dictionary."""
        return cls(
            id=data['id'],
            name=data['name'],
            type=ConnectionType(data.get('type', 'site-to-site')),
            local=LocalConfig(**data.get('local', {})),
            peer=PeerConfig(
                identifier=data['peer'].get('identifier', ''),
                address=data['peer'].get('address', ''),
                port=data['peer'].get('port', 500),
                nat_t_port=data['peer'].get('nat_t_port', 4500),
                auth_method=AuthMethod(data['peer'].get('auth_method', 'certificate')),
                psk=data['peer'].get('psk'),
                certificate_cn=data['peer'].get('certificate_cn')
            ),
            ike_proposal=IKEProposal(
                encryption=EncryptionAlgorithm(data.get('ike_proposal', {}).get('encryption', 'aes256-gcm')),
                integrity=IntegrityAlgorithm(data.get('ike_proposal', {}).get('integrity', 'sha256')),
                dh_group=DHGroup(data.get('ike_proposal', {}).get('dh_group', 19)),
                lifetime=data.get('ike_proposal', {}).get('lifetime', 86400)
            ),
            esp_proposal=ESPProposal(
                encryption=EncryptionAlgorithm(data.get('esp_proposal', {}).get('encryption', 'aes256-gcm')),
                integrity=IntegrityAlgorithm(data.get('esp_proposal', {}).get('integrity', 'sha256')),
                dh_group=DHGroup(data.get('esp_proposal', {}).get('dh_group', 19)) if data.get('esp_proposal', {}).get('dh_group') else None,
                lifetime=data.get('esp_proposal', {}).get('lifetime', 3600)
            ),
            traffic_selectors=[
                TrafficSelector(
                    local_subnets=[NetworkSubnet.from_cidr(s) for s in ts.get('local_subnets', [])],
                    remote_subnets=[NetworkSubnet.from_cidr(s) for s in ts.get('remote_subnets', [])],
                    protocol=ts.get('protocol', 'any'),
                    local_port=ts.get('local_port'),
                    remote_port=ts.get('remote_port')
                )
                for ts in data.get('traffic_selectors', [])
            ],
            dpd_interval=data.get('dpd_interval', 30),
            dpd_timeout=data.get('dpd_timeout', 120),
            reauth_time=data.get('reauth_time', 0),
            rekey_time=data.get('rekey_time', 0),
            mobike=data.get('mobike', True),
            enabled=data.get('enabled', True)
        )


@dataclass
class TunnelStats:
    """Tunnel statistics."""
    tunnel_id: str
    status: TunnelStatus = TunnelStatus.UNKNOWN
    uptime: int = 0
    bytes_in: int = 0
    bytes_out: int = 0
    packets_in: int = 0
    packets_out: int = 0
    last_activity: Optional[datetime] = None
    rekey_count: int = 0
    error_message: Optional[str] = None
    established_time: Optional[datetime] = None
    local_address: Optional[str] = None
    remote_address: Optional[str] = None
    local_spi: Optional[str] = None
    remote_spi: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'tunnel_id': self.tunnel_id,
            'status': self.status.value,
            'uptime': self.uptime,
            'bytes_in': self.bytes_in,
            'bytes_out': self.bytes_out,
            'packets_in': self.packets_in,
            'packets_out': self.packets_out,
            'last_activity': self.last_activity.isoformat() if self.last_activity else None,
            'rekey_count': self.rekey_count,
            'error_message': self.error_message,
            'established_time': self.established_time.isoformat() if self.established_time else None,
            'local_address': self.local_address,
            'remote_address': self.remote_address,
            'local_spi': self.local_spi,
            'remote_spi': self.remote_spi
        }


@dataclass
class Certificate:
    """Certificate information."""
    id: str
    common_name: str
    subject: str
    issuer: str
    serial_number: str
    not_before: datetime
    not_after: datetime
    fingerprint: str
    pem_data: Optional[str] = None
    private_key: Optional[str] = None
    is_ca: bool = False
    
    def is_valid(self) -> bool:
        """Check if certificate is currently valid."""
        now = datetime.utcnow()
        return self.not_before <= now <= self.not_after
    
    def days_until_expiry(self) -> int:
        """Get days until certificate expires."""
        return (self.not_after - datetime.utcnow()).days
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'id': self.id,
            'common_name': self.common_name,
            'subject': self.subject,
            'issuer': self.issuer,
            'serial_number': self.serial_number,
            'not_before': self.not_before.isoformat(),
            'not_after': self.not_after.isoformat(),
            'fingerprint': self.fingerprint,
            'is_ca': self.is_ca,
            'is_valid': self.is_valid(),
            'days_until_expiry': self.days_until_expiry()
        }


@dataclass
class DeviceInfo:
    """Device information for registration."""
    hostname: str
    os_type: str
    os_version: str
    architecture: str
    agent_version: str
    ip_addresses: List[str] = field(default_factory=list)
    mac_addresses: List[str] = field(default_factory=list)
    cpu_info: Optional[str] = None
    memory_mb: Optional[int] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'hostname': self.hostname,
            'os_type': self.os_type,
            'os_version': self.os_version,
            'architecture': self.architecture,
            'agent_version': self.agent_version,
            'ip_addresses': self.ip_addresses,
            'mac_addresses': self.mac_addresses,
            'cpu_info': self.cpu_info,
            'memory_mb': self.memory_mb
        }


@dataclass
class HealthStatus:
    """Agent health status."""
    healthy: bool = True
    service_running: bool = True
    tunnels_total: int = 0
    tunnels_up: int = 0
    tunnels_down: int = 0
    cpu_usage: float = 0.0
    memory_usage: float = 0.0
    disk_usage: float = 0.0
    last_heartbeat: Optional[datetime] = None
    last_policy_sync: Optional[datetime] = None
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'healthy': self.healthy,
            'service_running': self.service_running,
            'tunnels_total': self.tunnels_total,
            'tunnels_up': self.tunnels_up,
            'tunnels_down': self.tunnels_down,
            'cpu_usage': self.cpu_usage,
            'memory_usage': self.memory_usage,
            'disk_usage': self.disk_usage,
            'last_heartbeat': self.last_heartbeat.isoformat() if self.last_heartbeat else None,
            'last_policy_sync': self.last_policy_sync.isoformat() if self.last_policy_sync else None,
            'errors': self.errors,
            'warnings': self.warnings
        }
