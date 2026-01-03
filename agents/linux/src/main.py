"""
Linux IPsec Agent Main Module

Main entry point for the Linux IPsec agent.
"""

import os
import sys
import time
import signal
import logging
import argparse
import threading
from typing import Optional

from agents.common import (
    AgentConfig,
    APIClient,
    create_client_from_config,
    setup_logging,
    get_logger,
    DeviceInfo,
    TunnelConfig,
    HealthStatus,
    is_admin,
    get_hostname,
    get_os_info,
    get_ip_addresses,
    get_mac_addresses,
    generate_device_id,
    get_system_resources
)
from agents.linux.src.strongswan_manager import StrongSwanManager
from agents.linux.src.vici_client import VICIClient
from agents.linux.src.xfrm_interface import XFRMInterface


class LinuxIPsecAgent:
    """
    Linux IPsec Agent.
    
    Main agent class that coordinates StrongSwan-based IPsec management
    on Linux systems.
    """
    
    VERSION = '1.0.0'
    DEFAULT_CONFIG_PATH = '/etc/unified-ipsec/config.yaml'
    
    def __init__(self, config_path: str = None):
        """
        Initialize Linux IPsec agent.
        
        Args:
            config_path: Path to configuration file
        """
        self.config = AgentConfig(config_path or self.DEFAULT_CONFIG_PATH)
        
        # Setup logging
        self.logger = setup_logging(self.config, 'ipsec-agent-linux')
        
        # Device information
        self.device_id: Optional[str] = None
        self.device_info: Optional[DeviceInfo] = None
        
        # Component managers
        self.vici_client: Optional[VICIClient] = None
        self.strongswan: Optional[StrongSwanManager] = None
        self.xfrm: Optional[XFRMInterface] = None
        
        # API client
        self.api_client: Optional[APIClient] = None
        
        # Background tasks
        self._heartbeat_thread: Optional[threading.Thread] = None
        self._sync_thread: Optional[threading.Thread] = None
        self._monitor_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        
        # State
        self._running = False
        self._registered = False
        self._tunnels: dict = {}
    
    def initialize(self) -> bool:
        """
        Initialize all components.
        
        Returns:
            True if successful
        """
        self.logger.info("Initializing Linux IPsec Agent")
        
        # Check root privileges
        if not is_admin():
            self.logger.error("Root privileges required for IPsec management")
            return False
        
        try:
            # Initialize VICI client
            self.vici_client = VICIClient(
                socket_path=self.config.get('strongswan', 'vici_socket', 
                                           default='/var/run/charon.vici')
            )
            
            # Initialize StrongSwan manager
            self.strongswan = StrongSwanManager(self.vici_client)
            if not self.strongswan.initialize():
                # StrongSwan might not be running, try to start it
                self.logger.warning("StrongSwan not running, attempting to start")
                if self.strongswan.start_daemon():
                    time.sleep(2)  # Wait for daemon to start
                    if not self.strongswan.initialize():
                        self.logger.error("Failed to initialize StrongSwan")
                        return False
                else:
                    self.logger.error("Failed to start StrongSwan daemon")
                    return False
            
            # Initialize XFRM interface manager
            self.xfrm = XFRMInterface()
            
            # Initialize API client
            self.api_client = create_client_from_config(self.config)
            
            # Collect device info
            self._collect_device_info()
            
            self.logger.info("Linux IPsec Agent initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Initialization failed: {e}")
            return False
    
    def _collect_device_info(self):
        """Collect device information."""
        os_info = get_os_info()
        
        self.device_info = DeviceInfo(
            hostname=get_hostname(),
            os_type='linux',
            os_version=os_info.get('distribution', os_info.get('release', 'unknown')),
            architecture=os_info.get('machine', 'unknown'),
            agent_version=self.VERSION,
            ip_addresses=get_ip_addresses(),
            mac_addresses=get_mac_addresses(),
            cpu_info=os_info.get('processor'),
            memory_mb=self._get_memory_mb()
        )
        
        # Generate or load device ID
        self.device_id = self.config.get('agent', 'device_id')
        if not self.device_id:
            self.device_id = generate_device_id()
    
    def _get_memory_mb(self) -> int:
        """Get system memory in MB."""
        try:
            with open('/proc/meminfo', 'r') as f:
                for line in f:
                    if line.startswith('MemTotal:'):
                        # Value is in KB
                        kb = int(line.split()[1])
                        return kb // 1024
        except Exception:
            pass
        return 0
    
    def register(self) -> bool:
        """
        Register device with central server.
        
        Returns:
            True if successful
        """
        if not self.api_client or not self.device_info:
            return False
        
        try:
            self.logger.info("Registering device with central server")
            
            response = self.api_client.register_device({
                'hostname': self.device_info.hostname,
                'os_type': self.device_info.os_type,
                'os_version': self.device_info.os_version,
                'architecture': self.device_info.architecture,
                'agent_version': self.device_info.agent_version,
                'ip_addresses': self.device_info.ip_addresses,
                'mac_addresses': self.device_info.mac_addresses,
                'device_id': self.device_id
            })
            
            # Update device ID and API key from response
            if 'device_id' in response:
                self.device_id = response['device_id']
            if 'api_key' in response:
                self.api_client.session.headers['X-API-Key'] = response['api_key']
            
            self._registered = True
            self.logger.info(f"Device registered: {self.device_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Registration failed: {e}")
            return False
    
    def start(self):
        """Start the agent."""
        self.logger.info("Starting Linux IPsec Agent")
        
        if not self.initialize():
            self.logger.error("Failed to initialize agent")
            return
        
        # Register with server
        if self.api_client.health_check():
            self.register()
        else:
            self.logger.warning("Server not reachable - running in offline mode")
        
        # Initial policy sync
        self._sync_policies()
        
        # Start background tasks
        self._running = True
        self._start_background_tasks()
        
        self.logger.info("Linux IPsec Agent started")
    
    def _start_background_tasks(self):
        """Start background threads."""
        # Heartbeat thread
        self._heartbeat_thread = threading.Thread(
            target=self._heartbeat_loop,
            daemon=True
        )
        self._heartbeat_thread.start()
        
        # Policy sync thread
        self._sync_thread = threading.Thread(
            target=self._sync_loop,
            daemon=True
        )
        self._sync_thread.start()
        
        # Tunnel monitor thread
        self._monitor_thread = threading.Thread(
            target=self._monitor_loop,
            daemon=True
        )
        self._monitor_thread.start()
    
    def _heartbeat_loop(self):
        """Periodic heartbeat to server."""
        interval = self.config.get('agent', 'heartbeat_interval', default=60)
        
        while not self._stop_event.is_set():
            try:
                if self._registered and self.api_client:
                    self._send_heartbeat()
            except Exception as e:
                self.logger.error(f"Heartbeat failed: {e}")
            
            self._stop_event.wait(interval)
    
    def _send_heartbeat(self):
        """Send heartbeat to server."""
        health = self.get_health_status()
        self.api_client.send_heartbeat(self.device_id, health.to_dict())
    
    def _sync_loop(self):
        """Periodic policy synchronization."""
        interval = self.config.get('agent', 'sync_interval', default=300)
        
        while not self._stop_event.is_set():
            try:
                if self._registered and self.api_client:
                    self._sync_policies()
            except Exception as e:
                self.logger.error(f"Policy sync failed: {e}")
            
            self._stop_event.wait(interval)
    
    def _monitor_loop(self):
        """Monitor tunnel status."""
        interval = self.config.get('agent', 'monitor_interval', default=30)
        
        while not self._stop_event.is_set():
            try:
                self._check_tunnels()
            except Exception as e:
                self.logger.error(f"Tunnel monitoring error: {e}")
            
            self._stop_event.wait(interval)
    
    def _check_tunnels(self):
        """Check tunnel status and restart if needed."""
        for tunnel_id, tunnel in list(self._tunnels.items()):
            status = self.strongswan.get_connection_status(tunnel_id)
            
            if status.value == 'down' and tunnel.enabled:
                self.logger.warning(f"Tunnel {tunnel_id} is down, attempting restart")
                self.strongswan.initiate_connection(tunnel_id)
            
            # Update stats to server
            if self._registered and self.api_client:
                stats = self.strongswan.get_connection_stats(tunnel_id)
                if stats:
                    try:
                        self.api_client.update_tunnel_status(tunnel_id, stats.to_dict())
                    except Exception as e:
                        self.logger.debug(f"Failed to update tunnel stats: {e}")
    
    def _sync_policies(self):
        """Synchronize policies with server."""
        if not self.api_client or not self.device_id:
            return
        
        try:
            self.logger.info("Synchronizing policies")
            
            # Fetch policies for this device
            policies = self.api_client.get_policies(self.device_id)
            
            # Convert to TunnelConfig objects
            tunnels = []
            for policy in policies:
                # Get translated config for Linux
                translated = self.api_client.get_translated_policy(
                    policy['id'],
                    'linux'
                )
                
                if translated and 'config' in translated:
                    tunnel = TunnelConfig.from_dict(translated['config'])
                    tunnels.append(tunnel)
            
            # Sync tunnels
            self._apply_tunnels(tunnels)
            
            self.logger.info(f"Policy sync complete: {len(tunnels)} policies")
            
        except Exception as e:
            self.logger.error(f"Policy sync error: {e}")
    
    def _apply_tunnels(self, tunnels: list):
        """Apply tunnel configurations."""
        desired_ids = {t.id for t in tunnels}
        current_ids = set(self._tunnels.keys())
        
        # Remove old tunnels
        for tunnel_id in current_ids - desired_ids:
            self._remove_tunnel(tunnel_id)
        
        # Add/update tunnels
        for tunnel in tunnels:
            if tunnel.enabled:
                self._apply_tunnel(tunnel)
            elif tunnel.id in self._tunnels:
                self._remove_tunnel(tunnel.id)
    
    def _apply_tunnel(self, tunnel: TunnelConfig):
        """Apply a single tunnel configuration."""
        try:
            # Convert to VICI config
            vici_config = self.strongswan.tunnel_to_vici_config(tunnel)
            
            # Unload existing if present
            if tunnel.id in self._tunnels:
                self.strongswan.unload_connection(tunnel.id)
            
            # Load new configuration
            self.strongswan.load_connection(tunnel.id, vici_config)
            
            # Initiate connection
            self.strongswan.initiate_connection(tunnel.id)
            
            # Store tunnel
            self._tunnels[tunnel.id] = tunnel
            
            self.logger.info(f"Applied tunnel: {tunnel.name} ({tunnel.id})")
            
        except Exception as e:
            self.logger.error(f"Failed to apply tunnel {tunnel.id}: {e}")
    
    def _remove_tunnel(self, tunnel_id: str):
        """Remove a tunnel."""
        try:
            # Terminate and unload
            self.strongswan.terminate_connection(tunnel_id)
            self.strongswan.unload_connection(tunnel_id)
            
            if tunnel_id in self._tunnels:
                del self._tunnels[tunnel_id]
            
            self.logger.info(f"Removed tunnel: {tunnel_id}")
            
        except Exception as e:
            self.logger.error(f"Failed to remove tunnel {tunnel_id}: {e}")
    
    def get_health_status(self) -> HealthStatus:
        """
        Get current health status.
        
        Returns:
            HealthStatus instance
        """
        resources = get_system_resources()
        
        tunnels_up = 0
        tunnels_down = 0
        
        for tunnel_id in self._tunnels:
            status = self.strongswan.get_connection_status(tunnel_id)
            if status.value == 'up':
                tunnels_up += 1
            else:
                tunnels_down += 1
        
        errors = []
        warnings = []
        
        # Check StrongSwan
        if not self.strongswan.is_running():
            errors.append("StrongSwan daemon not running")
        
        # Check tunnels
        if tunnels_down > 0:
            warnings.append(f"{tunnels_down} tunnels are down")
        
        # Check resources
        if resources.get('cpu', 0) > 90:
            warnings.append("High CPU usage")
        
        if resources.get('memory', 0) > 90:
            warnings.append("High memory usage")
        
        return HealthStatus(
            healthy=len(errors) == 0,
            service_running=self._running and self.strongswan.is_running(),
            tunnels_total=len(self._tunnels),
            tunnels_up=tunnels_up,
            tunnels_down=tunnels_down,
            cpu_usage=resources.get('cpu', 0),
            memory_usage=resources.get('memory', 0),
            disk_usage=resources.get('disk', 0),
            errors=errors,
            warnings=warnings
        )
    
    def stop(self):
        """Stop the agent."""
        self.logger.info("Stopping Linux IPsec Agent")
        
        self._running = False
        self._stop_event.set()
        
        # Wait for threads
        for thread in [self._heartbeat_thread, self._sync_thread, self._monitor_thread]:
            if thread:
                thread.join(timeout=5)
        
        # Shutdown StrongSwan manager
        if self.strongswan:
            self.strongswan.shutdown()
        
        self.logger.info("Linux IPsec Agent stopped")
    
    def run(self):
        """Run agent in foreground."""
        self.start()
        
        # Setup signal handlers
        def signal_handler(signum, frame):
            self.stop()
            sys.exit(0)
        
        signal.signal(signal.SIGINT, signal_handler)
        signal.signal(signal.SIGTERM, signal_handler)
        
        # Keep running until stopped
        while self._running:
            time.sleep(1)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Linux IPsec Agent')
    parser.add_argument(
        '-c', '--config',
        help='Path to configuration file',
        default=None
    )
    parser.add_argument(
        '-d', '--daemon',
        help='Run as daemon',
        action='store_true'
    )
    parser.add_argument(
        '--version',
        action='version',
        version=f'Linux IPsec Agent v{LinuxIPsecAgent.VERSION}'
    )
    
    args = parser.parse_args()
    
    if args.daemon:
        # Daemonize
        import daemon
        with daemon.DaemonContext():
            agent = LinuxIPsecAgent(args.config)
            agent.run()
    else:
        agent = LinuxIPsecAgent(args.config)
        agent.run()


if __name__ == '__main__':
    main()
