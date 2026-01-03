"""
macOS IPsec Agent Main Entry Point
"""

import os
import sys
import signal
import logging
import argparse
import time
import threading
from pathlib import Path
from typing import Optional

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from common.config import AgentConfig
from common.api_client import APIClient
from common.logger import setup_logging
from common.models import AgentState, TunnelState as CommonTunnelState

from .tunnel_manager import MacOSTunnelManager, TunnelConfig, TunnelState
from .policy_manager import MacOSPolicyManager
from .keychain_manager import KeychainManager

logger = logging.getLogger(__name__)


class MacOSAgent:
    """
    Main macOS IPsec Agent class.
    Coordinates tunnel, policy, and certificate management.
    """
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize macOS agent.
        
        Args:
            config_path: Path to configuration file
        """
        self.config = AgentConfig(config_path)
        self.running = False
        self._shutdown_event = threading.Event()
        
        # Initialize components
        self.tunnel_manager = MacOSTunnelManager(
            state_callback=self._on_tunnel_state_change
        )
        self.policy_manager = MacOSPolicyManager()
        self.keychain_manager = KeychainManager()
        
        # API client for central management
        self.api_client: Optional[APIClient] = None
        
        # Agent state
        self.state = AgentState.INITIALIZING
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        logger.info(f"Received signal {signum}, shutting down...")
        self.stop()
    
    def _on_tunnel_state_change(self, name: str, state: TunnelState):
        """
        Handle tunnel state changes.
        
        Args:
            name: Tunnel name
            state: New state
        """
        logger.info(f"Tunnel {name} state changed to: {state.value}")
        
        # Report to central management
        if self.api_client:
            try:
                self.api_client.update_tunnel_status(
                    name,
                    state.value,
                    {}
                )
            except Exception as e:
                logger.error(f"Failed to report tunnel state: {e}")
    
    def initialize(self) -> bool:
        """
        Initialize the agent.
        
        Returns:
            True if successful
        """
        logger.info("Initializing macOS IPsec Agent...")
        
        try:
            # Setup logging
            setup_logging(
                name="ipsec-agent",
                log_level=self.config.get("log_level", "INFO"),
                log_file=self.config.get("log_file"),
                max_bytes=self.config.get("log_max_size", 10485760),
                backup_count=self.config.get("log_backup_count", 5)
            )
            
            # Initialize API client
            api_url = self.config.get("api_url")
            if api_url:
                self.api_client = APIClient(
                    base_url=api_url,
                    verify_ssl=self.config.get("verify_ssl", True),
                    timeout=self.config.get("api_timeout", 30)
                )
                
                # Authenticate
                api_key = self.config.get("api_key")
                if api_key:
                    self.api_client.set_api_key(api_key)
                else:
                    username = self.config.get("api_username")
                    password = self.config.get("api_password")
                    if username and password:
                        if not self.api_client.authenticate(username, password):
                            logger.warning("API authentication failed")
            
            # Enable packet filter if needed
            if self.config.get("enable_pf", True):
                self.policy_manager.enable_pf()
            
            # Add IPsec bypass rules
            self.policy_manager.add_ipsec_bypass()
            
            # Load existing configurations
            self._load_configurations()
            
            self.state = AgentState.READY
            logger.info("macOS IPsec Agent initialized successfully")
            return True
            
        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            self.state = AgentState.ERROR
            return False
    
    def _load_configurations(self):
        """Load configurations from central management."""
        if not self.api_client:
            return
        
        try:
            # Get device configuration
            device_id = self.config.get("device_id")
            if device_id:
                # Fetch tunnels
                tunnels = self.api_client.request("GET", f"/devices/{device_id}/tunnels")
                if tunnels:
                    for tunnel_data in tunnels:
                        config = self._parse_tunnel_config(tunnel_data)
                        self.tunnel_manager.create_tunnel(config)
                
                # Fetch policies
                policies = self.api_client.request("GET", f"/devices/{device_id}/policies")
                if policies:
                    self._apply_policies(policies)
                    
        except Exception as e:
            logger.error(f"Failed to load configurations: {e}")
    
    def _parse_tunnel_config(self, data: dict) -> TunnelConfig:
        """Parse tunnel configuration from API response."""
        return TunnelConfig(
            name=data.get("name", ""),
            remote_address=data.get("remote_address", ""),
            remote_id=data.get("remote_id", ""),
            local_id=data.get("local_id"),
            auth_method=data.get("auth_method", "certificate"),
            certificate_cn=data.get("certificate_cn"),
            psk=data.get("psk"),
            ike_encryption=data.get("ike_encryption", "aes256"),
            ike_integrity=data.get("ike_integrity", "sha256"),
            ike_dh_group=data.get("ike_dh_group", 14),
            esp_encryption=data.get("esp_encryption", "aes256"),
            esp_integrity=data.get("esp_integrity", "sha256"),
            esp_dh_group=data.get("esp_dh_group", 14),
            remote_subnets=data.get("remote_subnets", []),
            local_subnets=data.get("local_subnets", []),
            auto_connect=data.get("auto_connect", False),
            reconnect_on_failure=data.get("reconnect_on_failure", True),
            keep_alive_interval=data.get("keep_alive_interval", 20),
            dead_peer_detection=data.get("dead_peer_detection", True)
        )
    
    def _apply_policies(self, policies: list):
        """Apply policies from API response."""
        from .policy_manager import PolicyRule, PolicyAction, Protocol
        
        for policy_data in policies:
            try:
                policy = PolicyRule(
                    name=policy_data.get("name", ""),
                    action=PolicyAction(policy_data.get("action", "allow")),
                    source_address=policy_data.get("source_address", "any"),
                    source_port=policy_data.get("source_port"),
                    dest_address=policy_data.get("dest_address", "any"),
                    dest_port=policy_data.get("dest_port"),
                    protocol=Protocol(policy_data.get("protocol", 0)),
                    priority=policy_data.get("priority", 1000),
                    direction=policy_data.get("direction", "both"),
                    enabled=policy_data.get("enabled", True)
                )
                self.policy_manager.add_policy(policy)
            except Exception as e:
                logger.error(f"Failed to apply policy: {e}")
    
    def start(self):
        """Start the agent."""
        logger.info("Starting macOS IPsec Agent...")
        
        self.running = True
        self.state = AgentState.RUNNING
        
        # Start tunnel monitoring
        self.tunnel_manager.start_monitoring(
            interval=self.config.get("monitor_interval", 30)
        )
        
        # Connect auto-connect tunnels
        for name in self.tunnel_manager.list_tunnels():
            config = self.tunnel_manager.get_config(name)
            if config and config.auto_connect:
                logger.info(f"Auto-connecting tunnel: {name}")
                self.tunnel_manager.connect(name)
        
        # Register with central management
        self._register_device()
        
        # Start heartbeat thread
        heartbeat_thread = threading.Thread(
            target=self._heartbeat_loop,
            daemon=True
        )
        heartbeat_thread.start()
        
        # Start configuration sync thread
        sync_thread = threading.Thread(
            target=self._config_sync_loop,
            daemon=True
        )
        sync_thread.start()
        
        logger.info("macOS IPsec Agent started")
        
        # Main loop
        while self.running:
            try:
                self._shutdown_event.wait(timeout=1)
                if self._shutdown_event.is_set():
                    break
            except Exception as e:
                logger.error(f"Main loop error: {e}")
    
    def stop(self):
        """Stop the agent."""
        logger.info("Stopping macOS IPsec Agent...")
        
        self.running = False
        self.state = AgentState.STOPPING
        self._shutdown_event.set()
        
        # Stop tunnel monitoring
        self.tunnel_manager.stop_monitoring()
        
        # Disconnect tunnels
        for name in self.tunnel_manager.list_tunnels():
            try:
                self.tunnel_manager.disconnect(name)
            except Exception as e:
                logger.error(f"Failed to disconnect tunnel {name}: {e}")
        
        # Unregister from central management
        self._unregister_device()
        
        self.state = AgentState.STOPPED
        logger.info("macOS IPsec Agent stopped")
    
    def _register_device(self):
        """Register device with central management."""
        if not self.api_client:
            return
        
        try:
            import platform
            import socket
            import uuid
            
            # Get device info
            device_info = {
                "hostname": socket.gethostname(),
                "platform": "macos",
                "os_version": platform.mac_ver()[0],
                "agent_version": "1.0.0",
                "device_id": self.config.get("device_id") or str(uuid.uuid4()),
                "capabilities": ["ikev2", "certificate", "psk", "nat-t"]
            }
            
            response = self.api_client.request(
                "POST",
                "/devices/register",
                json=device_info
            )
            
            if response:
                # Save device ID if newly assigned
                if "device_id" in response:
                    self.config.set("device_id", response["device_id"])
                    self.config.save()
                
                logger.info("Device registered successfully")
                
        except Exception as e:
            logger.error(f"Failed to register device: {e}")
    
    def _unregister_device(self):
        """Unregister device from central management."""
        if not self.api_client:
            return
        
        try:
            device_id = self.config.get("device_id")
            if device_id:
                self.api_client.request(
                    "POST",
                    f"/devices/{device_id}/offline"
                )
        except Exception as e:
            logger.error(f"Failed to unregister device: {e}")
    
    def _heartbeat_loop(self):
        """Send periodic heartbeats to central management."""
        interval = self.config.get("heartbeat_interval", 60)
        
        while self.running:
            try:
                self._send_heartbeat()
            except Exception as e:
                logger.error(f"Heartbeat error: {e}")
            
            time.sleep(interval)
    
    def _send_heartbeat(self):
        """Send heartbeat to central management."""
        if not self.api_client:
            return
        
        device_id = self.config.get("device_id")
        if not device_id:
            return
        
        # Collect status
        tunnel_statuses = []
        for status in self.tunnel_manager.get_all_status():
            tunnel_statuses.append({
                "name": status.name,
                "state": status.state.value,
                "remote_address": status.remote_address,
                "bytes_in": status.bytes_in,
                "bytes_out": status.bytes_out
            })
        
        heartbeat = {
            "device_id": device_id,
            "state": self.state.value,
            "tunnels": tunnel_statuses,
            "pf_status": self.policy_manager.get_pf_status()
        }
        
        self.api_client.request(
            "POST",
            f"/devices/{device_id}/heartbeat",
            json=heartbeat
        )
    
    def _config_sync_loop(self):
        """Periodically sync configuration with central management."""
        interval = self.config.get("config_sync_interval", 300)
        
        while self.running:
            time.sleep(interval)
            
            try:
                self._sync_configuration()
            except Exception as e:
                logger.error(f"Config sync error: {e}")
    
    def _sync_configuration(self):
        """Sync configuration with central management."""
        if not self.api_client:
            return
        
        device_id = self.config.get("device_id")
        if not device_id:
            return
        
        try:
            config_data = self.api_client.request(
                "GET",
                f"/devices/{device_id}/config"
            )
            
            if config_data:
                # Apply updated configuration
                self._apply_config_updates(config_data)
                
        except Exception as e:
            logger.error(f"Failed to sync configuration: {e}")
    
    def _apply_config_updates(self, config_data: dict):
        """Apply configuration updates from central management."""
        # Update tunnels
        tunnels = config_data.get("tunnels", [])
        existing_tunnels = set(self.tunnel_manager.list_tunnels())
        new_tunnels = set(t.get("name") for t in tunnels)
        
        # Remove deleted tunnels
        for name in existing_tunnels - new_tunnels:
            logger.info(f"Removing deleted tunnel: {name}")
            self.tunnel_manager.delete_tunnel(name)
        
        # Add/update tunnels
        for tunnel_data in tunnels:
            config = self._parse_tunnel_config(tunnel_data)
            if config.name not in existing_tunnels:
                logger.info(f"Adding new tunnel: {config.name}")
                self.tunnel_manager.create_tunnel(config)
            else:
                # Check for updates
                existing_config = self.tunnel_manager.get_config(config.name)
                if existing_config and self._config_changed(existing_config, config):
                    logger.info(f"Updating tunnel: {config.name}")
                    self.tunnel_manager.update_config(config)
        
        # Update policies
        policies = config_data.get("policies", [])
        self.policy_manager.clear_policies()
        self._apply_policies(policies)
    
    def _config_changed(self, old: TunnelConfig, new: TunnelConfig) -> bool:
        """Check if tunnel configuration has changed."""
        return (
            old.remote_address != new.remote_address or
            old.remote_id != new.remote_id or
            old.auth_method != new.auth_method or
            old.remote_subnets != new.remote_subnets or
            old.local_subnets != new.local_subnets
        )
    
    def create_tunnel(
        self,
        name: str,
        remote_address: str,
        remote_id: str,
        **kwargs
    ) -> bool:
        """
        Create a new tunnel.
        
        Args:
            name: Tunnel name
            remote_address: Remote endpoint address
            remote_id: Remote identity
            **kwargs: Additional configuration
            
        Returns:
            True if successful
        """
        config = TunnelConfig(
            name=name,
            remote_address=remote_address,
            remote_id=remote_id,
            **kwargs
        )
        return self.tunnel_manager.create_tunnel(config)
    
    def connect_tunnel(self, name: str) -> bool:
        """
        Connect a tunnel.
        
        Args:
            name: Tunnel name
            
        Returns:
            True if successful
        """
        return self.tunnel_manager.connect(name)
    
    def disconnect_tunnel(self, name: str) -> bool:
        """
        Disconnect a tunnel.
        
        Args:
            name: Tunnel name
            
        Returns:
            True if successful
        """
        return self.tunnel_manager.disconnect(name)
    
    def get_tunnel_status(self, name: str) -> Optional[dict]:
        """
        Get tunnel status.
        
        Args:
            name: Tunnel name
            
        Returns:
            Status dictionary or None
        """
        status = self.tunnel_manager.get_status(name)
        if status:
            return {
                "name": status.name,
                "state": status.state.value,
                "remote_address": status.remote_address,
                "connected_at": status.connected_at.isoformat() if status.connected_at else None,
                "bytes_in": status.bytes_in,
                "bytes_out": status.bytes_out,
                "error": status.error_message
            }
        return None
    
    def install_certificate(
        self,
        cert_path: str,
        password: Optional[str] = None
    ) -> bool:
        """
        Install certificate.
        
        Args:
            cert_path: Path to certificate
            password: Certificate password
            
        Returns:
            True if successful
        """
        return self.keychain_manager.import_certificate(
            cert_path,
            password=password,
            allow_any_app=True
        )


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="macOS IPsec Agent"
    )
    parser.add_argument(
        "-c", "--config",
        help="Configuration file path",
        default="/etc/ipsec-agent/config.yaml"
    )
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0"
    )
    
    args = parser.parse_args()
    
    # Setup basic logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    
    # Check for root privileges
    if os.geteuid() != 0:
        logger.warning("Not running as root - some features may not work")
    
    # Create and start agent
    agent = MacOSAgent(config_path=args.config)
    
    if not agent.initialize():
        logger.error("Failed to initialize agent")
        sys.exit(1)
    
    try:
        agent.start()
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
    finally:
        agent.stop()


if __name__ == "__main__":
    main()
