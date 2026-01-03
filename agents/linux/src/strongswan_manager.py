"""
StrongSwan Manager Module

High-level manager for StrongSwan IPsec operations.
"""

import os
import logging
import subprocess
from typing import Dict, List, Any, Optional
from datetime import datetime

from agents.linux.src.vici_client import VICIClient, VICIError
from agents.common.models import (
    TunnelConfig,
    TunnelStatus,
    TunnelStats,
    AuthMethod
)

logger = logging.getLogger(__name__)


class StrongSwanManager:
    """
    StrongSwan IPsec manager.
    
    Manages StrongSwan daemon and IPsec connections via VICI interface.
    """
    
    CONFIG_DIR = '/etc/swanctl'
    CONF_FILE = '/etc/swanctl/swanctl.conf'
    CERTS_DIR = '/etc/swanctl/x509'
    CA_DIR = '/etc/swanctl/x509ca'
    PRIVATE_DIR = '/etc/swanctl/private'
    
    def __init__(self, vici_client: VICIClient = None):
        """
        Initialize StrongSwan manager.
        
        Args:
            vici_client: VICI client instance
        """
        self.vici = vici_client or VICIClient()
        self._connections: Dict[str, Dict] = {}
        self._initialized = False
    
    def initialize(self) -> bool:
        """
        Initialize StrongSwan manager.
        
        Returns:
            True if successful
        """
        try:
            # Ensure directories exist
            for dir_path in [self.CONFIG_DIR, self.CERTS_DIR, self.CA_DIR, self.PRIVATE_DIR]:
                os.makedirs(dir_path, exist_ok=True)
            
            # Connect to VICI
            if not self.vici.connect():
                logger.warning("Failed to connect to VICI - StrongSwan may not be running")
                return False
            
            # Get version info
            version = self.vici.version()
            logger.info(f"Connected to StrongSwan {version.get('version', 'unknown')}")
            
            self._initialized = True
            return True
            
        except Exception as e:
            logger.error(f"Failed to initialize StrongSwan manager: {e}")
            return False
    
    def is_running(self) -> bool:
        """Check if StrongSwan daemon is running."""
        try:
            result = subprocess.run(
                ['systemctl', 'is-active', 'strongswan'],
                capture_output=True,
                text=True
            )
            return result.stdout.strip() == 'active'
        except Exception:
            # Try alternative check
            return os.path.exists('/var/run/charon.vici')
    
    def start_daemon(self) -> bool:
        """Start StrongSwan daemon."""
        try:
            subprocess.run(
                ['systemctl', 'start', 'strongswan'],
                check=True
            )
            logger.info("StrongSwan daemon started")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to start StrongSwan: {e}")
            return False
    
    def stop_daemon(self) -> bool:
        """Stop StrongSwan daemon."""
        try:
            subprocess.run(
                ['systemctl', 'stop', 'strongswan'],
                check=True
            )
            logger.info("StrongSwan daemon stopped")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to stop StrongSwan: {e}")
            return False
    
    def restart_daemon(self) -> bool:
        """Restart StrongSwan daemon."""
        try:
            subprocess.run(
                ['systemctl', 'restart', 'strongswan'],
                check=True
            )
            logger.info("StrongSwan daemon restarted")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to restart StrongSwan: {e}")
            return False
    
    def reload_config(self) -> bool:
        """Reload StrongSwan configuration."""
        try:
            # Use swanctl to reload
            subprocess.run(
                ['swanctl', '--load-all'],
                check=True,
                capture_output=True
            )
            logger.info("StrongSwan configuration reloaded")
            return True
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to reload config: {e}")
            return False
    
    def load_connection(self, name: str, config: Dict) -> bool:
        """
        Load a connection via VICI.
        
        Args:
            name: Connection name
            config: Connection configuration
        
        Returns:
            True if successful
        """
        try:
            self.vici.load_conn(name, config)
            self._connections[name] = config
            logger.info(f"Loaded connection: {name}")
            return True
        except VICIError as e:
            logger.error(f"Failed to load connection {name}: {e}")
            return False
    
    def unload_connection(self, name: str) -> bool:
        """
        Unload a connection via VICI.
        
        Args:
            name: Connection name
        
        Returns:
            True if successful
        """
        try:
            self.vici.unload_conn(name)
            if name in self._connections:
                del self._connections[name]
            logger.info(f"Unloaded connection: {name}")
            return True
        except VICIError as e:
            logger.error(f"Failed to unload connection {name}: {e}")
            return False
    
    def initiate_connection(self, name: str, child: str = None) -> bool:
        """
        Initiate a connection.
        
        Args:
            name: Connection name
            child: Child SA name (defaults to same as connection)
        
        Returns:
            True if successful
        """
        try:
            child = child or name
            self.vici.initiate(child=child, ike=name)
            logger.info(f"Initiated connection: {name}")
            return True
        except VICIError as e:
            logger.error(f"Failed to initiate connection {name}: {e}")
            return False
    
    def terminate_connection(self, name: str, child: str = None) -> bool:
        """
        Terminate a connection.
        
        Args:
            name: Connection name
            child: Child SA name
        
        Returns:
            True if successful
        """
        try:
            self.vici.terminate(ike=name, child=child)
            logger.info(f"Terminated connection: {name}")
            return True
        except VICIError as e:
            logger.error(f"Failed to terminate connection {name}: {e}")
            return False
    
    def rekey_connection(self, name: str, child: str = None) -> bool:
        """
        Rekey a connection.
        
        Args:
            name: Connection name
            child: Child SA name
        
        Returns:
            True if successful
        """
        try:
            self.vici.rekey(ike=name, child=child)
            logger.info(f"Rekeyed connection: {name}")
            return True
        except VICIError as e:
            logger.error(f"Failed to rekey connection {name}: {e}")
            return False
    
    def get_sa_status(self, name: str = None) -> List[Dict]:
        """
        Get Security Association status.
        
        Args:
            name: Connection name filter
        
        Returns:
            List of SA status dictionaries
        """
        try:
            sas = self.vici.list_sas()
            
            if name:
                sas = [sa for sa in sas if name in sa]
            
            return sas
        except VICIError as e:
            logger.error(f"Failed to get SA status: {e}")
            return []
    
    def get_connection_status(self, name: str) -> Optional[TunnelStatus]:
        """
        Get connection status.
        
        Args:
            name: Connection name
        
        Returns:
            TunnelStatus
        """
        sas = self.get_sa_status(name)
        
        if not sas:
            return TunnelStatus.DOWN
        
        # Check SA state
        for sa_info in sas:
            if name in sa_info:
                sa = sa_info[name]
                state = sa.get('state', 'UNKNOWN').upper()
                
                if state == 'ESTABLISHED':
                    return TunnelStatus.UP
                elif state in ('CONNECTING', 'CREATED'):
                    return TunnelStatus.ESTABLISHING
                elif state == 'REKEYING':
                    return TunnelStatus.REKEYING
                elif state == 'DELETING':
                    return TunnelStatus.DOWN
        
        return TunnelStatus.UNKNOWN
    
    def get_connection_stats(self, name: str) -> Optional[TunnelStats]:
        """
        Get connection statistics.
        
        Args:
            name: Connection name
        
        Returns:
            TunnelStats instance
        """
        sas = self.get_sa_status(name)
        
        if not sas:
            return None
        
        for sa_info in sas:
            if name in sa_info:
                sa = sa_info[name]
                child_sas = sa.get('child-sas', {})
                
                bytes_in = 0
                bytes_out = 0
                packets_in = 0
                packets_out = 0
                
                for child in child_sas.values():
                    bytes_in += int(child.get('bytes-in', 0))
                    bytes_out += int(child.get('bytes-out', 0))
                    packets_in += int(child.get('packets-in', 0))
                    packets_out += int(child.get('packets-out', 0))
                
                established = sa.get('established', 0)
                
                return TunnelStats(
                    tunnel_id=name,
                    status=self.get_connection_status(name),
                    uptime=int(established) if established else 0,
                    bytes_in=bytes_in,
                    bytes_out=bytes_out,
                    packets_in=packets_in,
                    packets_out=packets_out,
                    last_activity=datetime.utcnow(),
                    local_address=sa.get('local-host'),
                    remote_address=sa.get('remote-host'),
                    local_spi=sa.get('local-spi'),
                    remote_spi=sa.get('remote-spi')
                )
        
        return None
    
    def list_connections(self) -> List[Dict]:
        """List all configured connections."""
        try:
            return self.vici.list_conns()
        except VICIError as e:
            logger.error(f"Failed to list connections: {e}")
            return []
    
    def tunnel_to_vici_config(self, tunnel: TunnelConfig) -> Dict:
        """
        Convert TunnelConfig to VICI connection format.
        
        Args:
            tunnel: Tunnel configuration
        
        Returns:
            VICI connection configuration dictionary
        """
        # IKE proposals
        ike_proposals = self._build_proposal(
            tunnel.ike_proposal.encryption.value,
            tunnel.ike_proposal.integrity.value,
            tunnel.ike_proposal.dh_group.value
        )
        
        # ESP proposals
        esp_proposals = self._build_proposal(
            tunnel.esp_proposal.encryption.value,
            tunnel.esp_proposal.integrity.value,
            tunnel.esp_proposal.dh_group.value if tunnel.esp_proposal.dh_group else None
        )
        
        # Local authentication
        local_auth = {
            'auth': 'pubkey' if tunnel.peer.auth_method == AuthMethod.CERTIFICATE else 'psk'
        }
        if tunnel.local.identifier:
            local_auth['id'] = tunnel.local.identifier
        
        # Remote authentication
        remote_auth = {
            'auth': 'pubkey' if tunnel.peer.auth_method == AuthMethod.CERTIFICATE else 'psk'
        }
        if tunnel.peer.identifier:
            remote_auth['id'] = tunnel.peer.identifier
        
        # Children (traffic selectors)
        children = {}
        for i, ts in enumerate(tunnel.traffic_selectors):
            child_name = f"{tunnel.name}_child_{i}" if len(tunnel.traffic_selectors) > 1 else tunnel.name
            
            children[child_name] = {
                'local_ts': [str(s) for s in ts.local_subnets],
                'remote_ts': [str(s) for s in ts.remote_subnets],
                'esp_proposals': [esp_proposals],
                'mode': 'tunnel',
                'start_action': 'trap',
                'close_action': 'restart',
                'dpd_action': 'restart',
                'rekey_time': str(tunnel.esp_proposal.lifetime)
            }
        
        # Connection config
        config = {
            'version': '2',
            'local_addrs': [tunnel.local.address] if tunnel.local.address != '0.0.0.0' else ['%any'],
            'remote_addrs': [tunnel.peer.address],
            'proposals': [ike_proposals],
            'rekey_time': str(tunnel.ike_proposal.lifetime),
            'local': local_auth,
            'remote': remote_auth,
            'children': children
        }
        
        # DPD settings
        if tunnel.dpd_interval:
            config['dpd_delay'] = str(tunnel.dpd_interval)
        if tunnel.dpd_timeout:
            config['dpd_timeout'] = str(tunnel.dpd_timeout)
        
        # MOBIKE
        if tunnel.mobike:
            config['mobike'] = 'yes'
        
        return config
    
    def _build_proposal(self, encryption: str, integrity: str, dh_group: int = None) -> str:
        """Build proposal string."""
        # Map encryption algorithms
        enc_map = {
            'aes128-cbc': 'aes128',
            'aes256-cbc': 'aes256',
            'aes128-gcm': 'aes128gcm128',
            'aes256-gcm': 'aes256gcm128',
            'chacha20poly1305': 'chacha20poly1305'
        }
        
        # Map integrity algorithms
        int_map = {
            'sha1': 'sha1',
            'sha256': 'sha256',
            'sha384': 'sha384',
            'sha512': 'sha512',
            'aes-xcbc': 'aesxcbc'
        }
        
        enc = enc_map.get(encryption, encryption)
        integ = int_map.get(integrity, integrity)
        
        proposal = f"{enc}-{integ}"
        
        if dh_group:
            dh_map = {
                14: 'modp2048',
                15: 'modp3072',
                16: 'modp4096',
                19: 'ecp256',
                20: 'ecp384',
                21: 'ecp521'
            }
            proposal += f"-{dh_map.get(dh_group, f'modp{dh_group}')}"
        
        return proposal
    
    def load_certificate(self, cert_pem: str, cert_type: str = 'x509') -> bool:
        """
        Load a certificate.
        
        Args:
            cert_pem: Certificate in PEM format
            cert_type: Certificate type
        
        Returns:
            True if successful
        """
        try:
            import base64
            
            # Extract DER from PEM
            lines = cert_pem.strip().split('\n')
            der_b64 = ''.join(
                line for line in lines
                if not line.startswith('-----')
            )
            
            self.vici.load_cert('X509', der_b64)
            logger.info("Loaded certificate via VICI")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load certificate: {e}")
            return False
    
    def load_private_key(self, key_pem: str, key_type: str = 'RSA') -> bool:
        """
        Load a private key.
        
        Args:
            key_pem: Private key in PEM format
            key_type: Key type (RSA, ECDSA)
        
        Returns:
            True if successful
        """
        try:
            import base64
            
            # Extract DER from PEM
            lines = key_pem.strip().split('\n')
            der_b64 = ''.join(
                line for line in lines
                if not line.startswith('-----')
            )
            
            self.vici.load_key(key_type, der_b64)
            logger.info(f"Loaded {key_type} key via VICI")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load private key: {e}")
            return False
    
    def shutdown(self):
        """Shutdown manager."""
        self.vici.disconnect()
        logger.info("StrongSwan manager shutdown")
