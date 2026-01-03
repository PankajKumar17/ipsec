"""
macOS Tunnel Manager
High-level tunnel management for macOS IPsec agent
"""

import logging
import threading
import time
from typing import Optional, Dict, List, Any, Callable
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from .keychain_manager import KeychainManager
from .network_extension import (
    NetworkExtensionManager,
    VPNConfiguration,
    VPNProtocol,
    AuthMethod
)

logger = logging.getLogger(__name__)


class TunnelState(Enum):
    """Tunnel states."""
    UNKNOWN = "unknown"
    DISCONNECTED = "disconnected"
    CONNECTING = "connecting"
    CONNECTED = "connected"
    DISCONNECTING = "disconnecting"
    ERROR = "error"


@dataclass
class TunnelStatus:
    """Current tunnel status."""
    name: str
    state: TunnelState
    remote_address: str
    local_address: Optional[str] = None
    connected_at: Optional[datetime] = None
    bytes_in: int = 0
    bytes_out: int = 0
    packets_in: int = 0
    packets_out: int = 0
    error_message: Optional[str] = None
    last_updated: datetime = field(default_factory=datetime.now)


@dataclass
class TunnelConfig:
    """Tunnel configuration."""
    name: str
    remote_address: str
    remote_id: str
    local_id: Optional[str] = None
    
    # Authentication
    auth_method: str = "certificate"
    certificate_cn: Optional[str] = None
    psk: Optional[str] = None
    
    # Crypto settings
    ike_encryption: str = "aes256"
    ike_integrity: str = "sha256"
    ike_dh_group: int = 14
    esp_encryption: str = "aes256"
    esp_integrity: str = "sha256"
    esp_dh_group: int = 14
    
    # Traffic
    remote_subnets: List[str] = field(default_factory=list)
    local_subnets: List[str] = field(default_factory=list)
    
    # Options
    auto_connect: bool = False
    reconnect_on_failure: bool = True
    keep_alive_interval: int = 20
    dead_peer_detection: bool = True


class MacOSTunnelManager:
    """
    High-level tunnel manager for macOS.
    Coordinates between NetworkExtension and Keychain.
    """
    
    def __init__(
        self,
        state_callback: Optional[Callable[[str, TunnelState], None]] = None
    ):
        """
        Initialize tunnel manager.
        
        Args:
            state_callback: Callback for state changes
        """
        self.network_manager = NetworkExtensionManager()
        self.keychain_manager = KeychainManager()
        self.state_callback = state_callback
        
        self._tunnels: Dict[str, TunnelConfig] = {}
        self._status: Dict[str, TunnelStatus] = {}
        self._lock = threading.Lock()
        self._monitor_thread: Optional[threading.Thread] = None
        self._running = False
    
    def create_tunnel(self, config: TunnelConfig) -> bool:
        """
        Create a new tunnel.
        
        Args:
            config: Tunnel configuration
            
        Returns:
            True if successful
        """
        logger.info(f"Creating tunnel: {config.name}")
        
        try:
            # Convert to VPN configuration
            vpn_config = self._to_vpn_config(config)
            
            # Create VPN configuration
            if not self.network_manager.create_vpn_configuration(vpn_config):
                logger.error(f"Failed to create VPN configuration: {config.name}")
                return False
            
            # Store configuration
            with self._lock:
                self._tunnels[config.name] = config
                self._status[config.name] = TunnelStatus(
                    name=config.name,
                    state=TunnelState.DISCONNECTED,
                    remote_address=config.remote_address
                )
            
            logger.info(f"Tunnel created successfully: {config.name}")
            return True
            
        except Exception as e:
            logger.error(f"Error creating tunnel {config.name}: {e}")
            return False
    
    def _to_vpn_config(self, config: TunnelConfig) -> VPNConfiguration:
        """Convert TunnelConfig to VPNConfiguration."""
        
        auth_method = AuthMethod.CERTIFICATE
        if config.auth_method.lower() in ["psk", "shared_secret"]:
            auth_method = AuthMethod.SHARED_SECRET
        
        return VPNConfiguration(
            name=config.name,
            server=config.remote_address,
            remote_id=config.remote_id,
            local_id=config.local_id,
            protocol=VPNProtocol.IKEV2,
            auth_method=auth_method,
            certificate_cn=config.certificate_cn,
            shared_secret=config.psk,
            ike_sa_encryption=self._map_encryption(config.ike_encryption),
            ike_sa_integrity=self._map_integrity(config.ike_integrity),
            ike_sa_dh_group=config.ike_dh_group,
            child_sa_encryption=self._map_encryption(config.esp_encryption),
            child_sa_integrity=self._map_integrity(config.esp_integrity),
            child_sa_dh_group=config.esp_dh_group,
            remote_subnets=config.remote_subnets,
            local_subnets=config.local_subnets,
            enable_dead_peer_detection=config.dead_peer_detection,
            nat_keepalive=config.keep_alive_interval,
            on_demand_enabled=config.auto_connect
        )
    
    def _map_encryption(self, alg: str) -> str:
        """Map encryption algorithm name."""
        mapping = {
            "aes256": "AES-256",
            "aes128": "AES-128",
            "aes256gcm": "AES-256-GCM",
            "3des": "3DES"
        }
        return mapping.get(alg.lower(), "AES-256")
    
    def _map_integrity(self, alg: str) -> str:
        """Map integrity algorithm name."""
        mapping = {
            "sha256": "SHA2-256",
            "sha384": "SHA2-384",
            "sha512": "SHA2-512",
            "sha1": "SHA1"
        }
        return mapping.get(alg.lower(), "SHA2-256")
    
    def delete_tunnel(self, name: str) -> bool:
        """
        Delete a tunnel.
        
        Args:
            name: Tunnel name
            
        Returns:
            True if successful
        """
        logger.info(f"Deleting tunnel: {name}")
        
        try:
            # Disconnect first if connected
            status = self.get_status(name)
            if status and status.state == TunnelState.CONNECTED:
                self.disconnect(name)
                time.sleep(1)
            
            # Remove VPN configuration
            if not self.network_manager.remove_vpn_configuration(name):
                logger.warning(f"Failed to remove VPN configuration: {name}")
            
            # Remove from tracking
            with self._lock:
                self._tunnels.pop(name, None)
                self._status.pop(name, None)
            
            logger.info(f"Tunnel deleted: {name}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting tunnel {name}: {e}")
            return False
    
    def connect(self, name: str) -> bool:
        """
        Connect a tunnel.
        
        Args:
            name: Tunnel name
            
        Returns:
            True if connection initiated
        """
        logger.info(f"Connecting tunnel: {name}")
        
        self._update_state(name, TunnelState.CONNECTING)
        
        if self.network_manager.connect_vpn(name):
            # Wait for connection
            for _ in range(30):  # 30 second timeout
                time.sleep(1)
                vpn_status = self.network_manager.get_vpn_status(name)
                if vpn_status.get("connected"):
                    self._update_state(name, TunnelState.CONNECTED)
                    return True
            
            logger.error(f"Connection timeout: {name}")
            self._update_state(name, TunnelState.ERROR, "Connection timeout")
            return False
        
        self._update_state(name, TunnelState.ERROR, "Failed to initiate connection")
        return False
    
    def disconnect(self, name: str) -> bool:
        """
        Disconnect a tunnel.
        
        Args:
            name: Tunnel name
            
        Returns:
            True if disconnection initiated
        """
        logger.info(f"Disconnecting tunnel: {name}")
        
        self._update_state(name, TunnelState.DISCONNECTING)
        
        if self.network_manager.disconnect_vpn(name):
            self._update_state(name, TunnelState.DISCONNECTED)
            return True
        
        return False
    
    def get_status(self, name: str) -> Optional[TunnelStatus]:
        """
        Get tunnel status.
        
        Args:
            name: Tunnel name
            
        Returns:
            Tunnel status or None
        """
        with self._lock:
            status = self._status.get(name)
            
        if status:
            # Update from system
            vpn_status = self.network_manager.get_vpn_status(name)
            if vpn_status.get("connected"):
                status.state = TunnelState.CONNECTED
            elif vpn_status.get("status") == "Connecting":
                status.state = TunnelState.CONNECTING
            elif vpn_status.get("status") == "Disconnected":
                status.state = TunnelState.DISCONNECTED
            
            status.last_updated = datetime.now()
        
        return status
    
    def get_all_status(self) -> List[TunnelStatus]:
        """
        Get status for all tunnels.
        
        Returns:
            List of tunnel statuses
        """
        statuses = []
        with self._lock:
            for name in self._tunnels:
                status = self.get_status(name)
                if status:
                    statuses.append(status)
        return statuses
    
    def _update_state(
        self,
        name: str,
        state: TunnelState,
        error: Optional[str] = None
    ):
        """Update tunnel state."""
        with self._lock:
            if name in self._status:
                self._status[name].state = state
                self._status[name].error_message = error
                self._status[name].last_updated = datetime.now()
                
                if state == TunnelState.CONNECTED:
                    self._status[name].connected_at = datetime.now()
        
        if self.state_callback:
            self.state_callback(name, state)
    
    def start_monitoring(self, interval: int = 30):
        """
        Start monitoring tunnels.
        
        Args:
            interval: Check interval in seconds
        """
        if self._running:
            return
        
        self._running = True
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            args=(interval,),
            daemon=True
        )
        self._monitor_thread.start()
        logger.info("Tunnel monitoring started")
    
    def stop_monitoring(self):
        """Stop monitoring tunnels."""
        self._running = False
        if self._monitor_thread:
            self._monitor_thread.join(timeout=5)
        logger.info("Tunnel monitoring stopped")
    
    def _monitor_loop(self, interval: int):
        """Monitor loop."""
        while self._running:
            try:
                with self._lock:
                    tunnel_names = list(self._tunnels.keys())
                
                for name in tunnel_names:
                    self._check_tunnel(name)
                
            except Exception as e:
                logger.error(f"Monitor error: {e}")
            
            time.sleep(interval)
    
    def _check_tunnel(self, name: str):
        """Check tunnel status and reconnect if needed."""
        config = self._tunnels.get(name)
        if not config:
            return
        
        status = self.get_status(name)
        if not status:
            return
        
        # Check for reconnection
        if config.reconnect_on_failure and config.auto_connect:
            if status.state in [TunnelState.DISCONNECTED, TunnelState.ERROR]:
                logger.info(f"Auto-reconnecting tunnel: {name}")
                self.connect(name)
    
    def install_certificate(
        self,
        cert_path: str,
        password: Optional[str] = None
    ) -> bool:
        """
        Install certificate for VPN authentication.
        
        Args:
            cert_path: Path to certificate file
            password: Certificate password
            
        Returns:
            True if successful
        """
        return self.keychain_manager.import_certificate(
            cert_path,
            password=password,
            allow_any_app=True
        )
    
    def list_tunnels(self) -> List[str]:
        """
        List configured tunnels.
        
        Returns:
            List of tunnel names
        """
        with self._lock:
            return list(self._tunnels.keys())
    
    def get_config(self, name: str) -> Optional[TunnelConfig]:
        """
        Get tunnel configuration.
        
        Args:
            name: Tunnel name
            
        Returns:
            Tunnel configuration or None
        """
        with self._lock:
            return self._tunnels.get(name)
    
    def update_config(self, config: TunnelConfig) -> bool:
        """
        Update tunnel configuration.
        
        Args:
            config: New configuration
            
        Returns:
            True if successful
        """
        # Delete and recreate
        if self.delete_tunnel(config.name):
            return self.create_tunnel(config)
        return False


def main():
    """Test tunnel manager."""
    logging.basicConfig(level=logging.DEBUG)
    
    manager = MacOSTunnelManager()
    
    # Example configuration
    config = TunnelConfig(
        name="test-vpn",
        remote_address="vpn.example.com",
        remote_id="vpn.example.com",
        auth_method="certificate",
        certificate_cn="client.example.com",
        remote_subnets=["10.0.0.0/8"]
    )
    
    print(f"Creating tunnel: {config.name}")
    # manager.create_tunnel(config)  # Uncomment to test


if __name__ == "__main__":
    main()
