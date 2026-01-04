"""
Windows IPsec Agent Main Module

Main entry point for the Windows IPsec agent.
"""

import os
import sys
import atexit

# Add the project root to the path so we can import the common package
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import time
import signal
import logging
import argparse
import threading
from typing import Optional

from common import (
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
from wfp_manager import WFPManager
from policy_manager import WindowsPolicyManager
from tunnel_manager import WindowsTunnelManager
from certificate_store import WindowsCertificateStore


# Path to Wintun DLL
WINTUN_DLL_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'wintun.dll'))


class WindowsIPsecAgent:
    """
    Windows IPsec Agent.
    
    Main agent class that coordinates all components for IPsec management
    on Windows systems.
    """
    
    VERSION = '1.0.0'
    
    def __init__(self, config_path: str = None):
        """
        Initialize Windows IPsec agent.
        
        Args:
            config_path: Path to configuration file
        """
        # Default config path
        if not config_path:
            # Check for local config first (development mode)
            local_config = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'config', 'config.yaml'))
            if os.path.exists(local_config):
                print(f"DEBUG: Using local config file: {local_config}", flush=True)
                config_path = local_config
            else:
                config_path = os.path.join(
                    os.environ.get('PROGRAMDATA', 'C:\\ProgramData'),
                    'UnifiedIPsec',
                    'config.yaml'
                )
                print(f"DEBUG: Using system config file: {config_path}", flush=True)
        
        # Load configuration
        self.config = AgentConfig(config_path)

        # Disable file logging to avoid Windows file permission/log handler issues during debugging
        self.config.set('logging', 'file', None)
        self.config.set('logging', 'console', True)
        
        # Setup logging
        self.logger = setup_logging(self.config, 'ipsec-agent-windows')
        
        # Device information
        self.device_id: Optional[str] = None
        self.device_info: Optional[DeviceInfo] = None
        
        # Component managers
        self.wfp_manager: Optional[WFPManager] = None
        self.policy_manager: Optional[WindowsPolicyManager] = None
        self.tunnel_manager: Optional[WindowsTunnelManager] = None
        self.cert_store: Optional[WindowsCertificateStore] = None
        
        # API client
        self.api_client: Optional[APIClient] = None
        
        # Background tasks
        self._heartbeat_thread: Optional[threading.Thread] = None
        self._sync_thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        
        # State
        self._running = False
        self._registered = False
    
    def initialize(self) -> bool:
        """
        Initialize all components.
        
        Returns:
            True if successful
        """
        self.logger.info("Initializing Windows IPsec Agent")
        
        # Check admin privileges
        if not is_admin():
            self.logger.warning("Running without administrator privileges - some features may be limited")
        
        try:
            # Initialize components
            self.wfp_manager = WFPManager()
            print("DEBUG: WFP manager created", flush=True)
            if not self.wfp_manager.initialize():
                self.logger.error("Failed to initialize WFP manager")
                print("DEBUG: WFP manager init returned False", flush=True)
                return False
            print("DEBUG: WFP manager initialized", flush=True)
            
            self.policy_manager = WindowsPolicyManager(self.wfp_manager)
            print("DEBUG: Policy manager created", flush=True)
            if not self.policy_manager.initialize():
                self.logger.error("Failed to initialize policy manager")
                print("DEBUG: Policy manager init returned False", flush=True)
                return False
            print("DEBUG: Policy manager initialized", flush=True)
            
            self.tunnel_manager = WindowsTunnelManager(
                self.wfp_manager,
                self.policy_manager,
                wintun_dll_path=WINTUN_DLL_PATH
            )
            print("DEBUG: Tunnel manager created", flush=True)
            if not self.tunnel_manager.initialize():
                self.logger.error("Failed to initialize tunnel manager")
                print("DEBUG: Tunnel manager init returned False", flush=True)
                return False
            print("DEBUG: Tunnel manager initialized", flush=True)
            
            print("DEBUG: About to create WindowsCertificateStore", flush=True)
            self.cert_store = WindowsCertificateStore()
            print("DEBUG: cert_store created", flush=True)
            
            # Initialize API client
            print("DEBUG: About to create API client", flush=True)
            self.api_client = create_client_from_config(self.config)
            print("DEBUG: API client created", flush=True)
            
            # Collect device info
            print("DEBUG: About to collect device info", flush=True)
            self._collect_device_info()
            print("DEBUG: Device info collected", flush=True)
            
            self.logger.info("Windows IPsec Agent initialized successfully")
            print("DEBUG: Returning True from initialize", flush=True)
            return True
            
        except Exception as e:
            self.logger.error(f"Initialization failed: {e}")
            print(f"DEBUG: Exception in initialize: {e}", flush=True)
            import traceback
            traceback.print_exc()
            return False
    
    def _collect_device_info(self):
        """Collect device information."""
        print("DEBUG: Entering _collect_device_info", flush=True)
        
        try:
            print("DEBUG: Calling get_os_info", flush=True)
            os_info = get_os_info()
            print(f"DEBUG: os_info collected: {os_info}", flush=True)
            
            print("DEBUG: Calling get_hostname", flush=True)
            hostname = get_hostname()
            print(f"DEBUG: hostname collected: {hostname}", flush=True)
            
            print("DEBUG: Calling get_ip_addresses", flush=True)
            ip_addresses = get_ip_addresses()
            print(f"DEBUG: ip_addresses collected: {ip_addresses}", flush=True)
            
            print("DEBUG: Calling get_mac_addresses", flush=True)
            mac_addresses = get_mac_addresses()
            print(f"DEBUG: mac_addresses collected: {mac_addresses}", flush=True)
            
            print("DEBUG: Calling _get_memory_mb", flush=True)
            memory_mb = self._get_memory_mb()
            print(f"DEBUG: memory_mb collected: {memory_mb}", flush=True)
            
            self.device_info = DeviceInfo(
                hostname=hostname,
                os_type='windows',
                os_version=f"{os_info.get('release', '')} {os_info.get('edition', '')}",
                architecture=os_info.get('machine', 'unknown'),
                agent_version=self.VERSION,
                ip_addresses=ip_addresses,
                mac_addresses=mac_addresses,
                cpu_info=os_info.get('processor'),
                memory_mb=memory_mb
            )
            
            # Generate or load device ID
            print("DEBUG: Getting device_id from config", flush=True)
            self.device_id = self.config.get('agent', 'device_id')
            if not self.device_id:
                print("DEBUG: Generating new device_id (inlined)", flush=True)
                # Inline generate_device_id for debugging
                try:
                    import uuid
                    import platform
                    print("DEBUG: Getting hostname for ID", flush=True)
                    hname = get_hostname()
                    print(f"DEBUG: Hostname: {hname}", flush=True)
                    
                    print("DEBUG: Getting machine info", flush=True)
                    machine = platform.machine()
                    print(f"DEBUG: Machine: {machine}", flush=True)
                    
                    hardware_info = f"{hname}-{machine}"
                    
                    print("DEBUG: Using already collected MAC addresses for ID", flush=True)
                    # Use the mac_addresses variable from earlier in the function
                    macs = mac_addresses
                    print(f"DEBUG: MACs: {macs}", flush=True)
                    
                    if macs:
                        hardware_info += f"-{macs[0]}"
                    
                    print(f"DEBUG: Hardware info string: {hardware_info}", flush=True)
                    
                    print("DEBUG: Generating UUID5", flush=True)
                    namespace = uuid.UUID('6ba7b810-9dad-11d1-80b4-00c04fd430c8')
                    self.device_id = str(uuid.uuid5(namespace, hardware_info))
                    print(f"DEBUG: Generated device_id: {self.device_id}", flush=True)
                except Exception as e:
                    print(f"DEBUG: Error generating device ID: {e}", flush=True)
                    import traceback
                    traceback.print_exc()
                    raise
            else:
                print(f"DEBUG: Loaded device_id: {self.device_id}", flush=True)
        except Exception as e:
            print(f"DEBUG: Exception in _collect_device_info: {e}", flush=True)
            import traceback
            traceback.print_exc()
            raise
    
    def _get_memory_mb(self) -> int:
        """Get system memory in MB."""
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            c_ulong = ctypes.c_ulong
            
            class MEMORYSTATUS(ctypes.Structure):
                _fields_ = [
                    ('dwLength', c_ulong),
                    ('dwMemoryLoad', c_ulong),
                    ('dwTotalPhys', c_ulong),
                    ('dwAvailPhys', c_ulong),
                    ('dwTotalPageFile', c_ulong),
                    ('dwAvailPageFile', c_ulong),
                    ('dwTotalVirtual', c_ulong),
                    ('dwAvailVirtual', c_ulong)
                ]
            
            mem = MEMORYSTATUS()
            mem.dwLength = ctypes.sizeof(MEMORYSTATUS)
            kernel32.GlobalMemoryStatus(ctypes.byref(mem))
            return mem.dwTotalPhys // (1024 * 1024)
        except Exception:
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
        self.logger.info("Starting Windows IPsec Agent")
        print("DEBUG: start() called", flush=True)
        try:
            if not self.initialize():
                self.logger.error("Failed to initialize agent")
                print("DEBUG: initialize() failed", flush=True)
                return

            print("DEBUG: initialized successfully", flush=True)

            # Ensure the main loop stays alive even if later steps fail
            self._running = True
            print(f"DEBUG: _running set to {self._running} immediately after initialize", flush=True)

            # Register with server
            print("DEBUG: about to do health check", flush=True)
            try:
                health_ok = self.api_client.health_check()
                print(f"DEBUG: health check result: {health_ok}", flush=True)
            except Exception as e:
                print(f"DEBUG: health check exception: {e}", flush=True)
                health_ok = False

            if health_ok:
                print("DEBUG: health check passed, registering...", flush=True)
                try:
                    self.register()
                    print("DEBUG: registration complete", flush=True)
                except Exception as e:
                    print(f"DEBUG: registration exception: {e}", flush=True)
            else:
                self.logger.warning("Server not reachable - running in offline mode")
                print("DEBUG: health check failed", flush=True)

            print("DEBUG: about to sync policies", flush=True)
            # Initial policy sync
            try:
                self._sync_policies()
            except Exception as e:
                print(f"DEBUG: sync policies exception: {e}", flush=True)

            print("DEBUG: about to start background tasks (disabled)", flush=True)
            # Start background tasks
            self._start_background_tasks()

            print(f"DEBUG: _running = {self._running}", flush=True)
            self.logger.info("Windows IPsec Agent started (background tasks disabled)")
            print("DEBUG: start() complete", flush=True)
        except BaseException as e:
            print(f"DEBUG: BaseException in start(): {e}", flush=True)
            import traceback
            traceback.print_exc()
            raise
    
    def _start_background_tasks(self):
        """Start background threads."""
        print("DEBUG: Background tasks disabled for stability", flush=True)
        # Disable background threads to avoid crashes during debugging
    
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
        """Periodic policy and tunnel synchronization."""
        interval = self.config.get('agent', 'sync_interval', default=300)
        
        while not self._stop_event.is_set():
            try:
                if self._registered and self.api_client:
                    self._sync_policies()
                    self._sync_tunnels()
                    self._report_tunnel_stats()
            except Exception as e:
                self.logger.error(f"Sync failed: {e}")
            
            self._stop_event.wait(interval)
    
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
                # Get translated config for Windows
                translated = self.api_client.get_translated_policy(
                    policy['id'],
                    'windows'
                )
                
                if translated and 'config' in translated:
                    tunnel = TunnelConfig.from_dict(translated['config'])
                    tunnels.append(tunnel)
            
            # Sync with tunnel manager
            results = self.tunnel_manager.sync_tunnels(tunnels)
            
            success_count = sum(1 for r in results.values() if r)
            self.logger.info(f"Policy sync complete: {success_count}/{len(tunnels)} successful")
            
        except Exception as e:
            self.logger.error(f"Policy sync error: {e}")
    
    def _sync_tunnels(self):
        """Synchronize tunnels with server."""
        if not self.api_client or not self.device_id:
            return
        
        try:
            self.logger.info("Synchronizing tunnels")
            
            # Fetch tunnels assigned to this device
            tunnels = self.api_client.get_tunnels(device_id=self.device_id)
            
            # Get current tunnels
            current_tunnels = self.tunnel_manager.list_tunnels()
            current_ids = {t['id'] for t in current_tunnels}
            server_ids = {t['id'] for t in tunnels}
            
            # Add new tunnels
            for tunnel_data in tunnels:
                if tunnel_data['id'] not in current_ids:
                    self.logger.info(f"Establishing new tunnel: {tunnel_data['name']}")
                    tunnel_config = self._build_tunnel_config(tunnel_data)
                    if tunnel_config:
                        self.tunnel_manager.add_tunnel(tunnel_config)
            
            # Remove deleted tunnels
            for tunnel_id in current_ids - server_ids:
                self.logger.info(f"Removing tunnel: {tunnel_id}")
                self.tunnel_manager.remove_tunnel(tunnel_id)
            
            self.logger.info(f"Tunnel sync complete: {len(tunnels)} tunnels")
            
        except Exception as e:
            self.logger.error(f"Tunnel sync error: {e}")
    
    def _build_tunnel_config(self, tunnel_data: dict):
        """Build TunnelConfig from server data."""
        from common.models import (
            TunnelConfig, LocalConfig, PeerConfig, IKEProposal, ESPProposal,
            ConnectionType, AuthMethod, EncryptionAlgorithm, IntegrityAlgorithm, DHGroup,
            TrafficSelector, NetworkSubnet
        )
        
        try:
            def _map_encryption(enc: str) -> str:
                """Map server encryption names to agent enum values."""
                if not enc:
                    return 'aes256-gcm'
                e = str(enc).strip().lower()
                # Server/UI uses aes256/aes128/3des; strongSwan 'aes256' is AES-CBC.
                if e in ('aes256', 'aes-256', 'aes_256'):
                    return 'aes256-cbc'
                if e in ('aes128', 'aes-128', 'aes_128'):
                    return 'aes128-cbc'
                if e in ('aes256gcm', 'aes-256-gcm', 'aes256-gcm'):
                    return 'aes256-gcm'
                if e in ('aes128gcm', 'aes-128-gcm', 'aes128-gcm'):
                    return 'aes128-gcm'
                if e in ('chacha20', 'chacha20poly1305', 'chacha20-poly1305'):
                    return 'chacha20poly1305'
                # Fallback to a safe supported default
                return 'aes256-gcm'

            def _map_integrity(integ: str) -> str:
                if not integ:
                    return 'sha256'
                i = str(integ).strip().lower()
                if i in ('sha256', 'sha-256'):
                    return 'sha256'
                if i in ('sha384', 'sha-384'):
                    return 'sha384'
                if i in ('sha512', 'sha-512'):
                    return 'sha512'
                if i in ('aes-xcbc', 'aesxcbc'):
                    return 'aes-xcbc'
                return 'sha256'

            def _map_dh_group(dh) -> int:
                """Map server DH group values to numeric group used by DHGroup enum."""
                if dh is None:
                    return 19
                # Server may send strings like modp2048/group14 or an int.
                if isinstance(dh, int):
                    return dh
                s = str(dh).strip().lower()
                if s in ('modp2048', 'group14', 'dh14', '14'):
                    return 14
                if s in ('modp3072', 'group15', 'dh15', '15'):
                    return 15
                if s in ('modp4096', 'group16', 'dh16', '16'):
                    return 16
                if s in ('19', 'dh19', 'ecp256', 'ecp-256'):
                    return 19
                if s in ('20', 'dh20', 'ecp384', 'ecp-384'):
                    return 20
                if s in ('21', 'dh21', 'ecp521', 'ecp-521'):
                    return 21
                return 19

            # Build LocalConfig
            local_config = LocalConfig(
                identifier=tunnel_data.get('local_id', ''),
                address=tunnel_data.get('local_address', '0.0.0.0')
            )
            
            # Build PeerConfig
            auth_method_str = tunnel_data.get('auth_method', 'psk')
            auth_method = AuthMethod.PSK if auth_method_str == 'psk' else AuthMethod.CERTIFICATE

            config = tunnel_data.get('config', {}) or {}
            # Server sends PSK and crypto at top-level; support both.
            psk_value = tunnel_data.get('psk') or config.get('psk')
            
            peer_config = PeerConfig(
                identifier=tunnel_data.get('remote_id', ''),
                address=tunnel_data.get('remote_gateway', ''),
                port=500,
                nat_t_port=4500,
                auth_method=auth_method,
                psk=psk_value,
                certificate_cn=config.get('certificate')
            )
            
            # Build IKE Proposal
            # Crypto/proposal mapping
            enc_raw = tunnel_data.get('encryption_algorithm') or config.get('encryption')
            integ_raw = tunnel_data.get('integrity_algorithm') or config.get('integrity')
            dh_raw = tunnel_data.get('dh_group') or config.get('dh_group')

            enc_value = _map_encryption(enc_raw)
            integ_value = _map_integrity(integ_raw)
            dh_value = _map_dh_group(dh_raw)

            ike_proposal = IKEProposal(
                encryption=EncryptionAlgorithm(enc_value),
                integrity=IntegrityAlgorithm(integ_value),
                dh_group=DHGroup(dh_value),
                lifetime=config.get('lifetime', 86400)
            )
            
            # Build ESP Proposal
            esp_proposal = ESPProposal(
                encryption=EncryptionAlgorithm(enc_value),
                integrity=IntegrityAlgorithm(integ_value),
                dh_group=DHGroup(dh_value),
                lifetime=config.get('esp_lifetime', 3600)
            )
            
            # Build Traffic Selectors
            traffic_selectors = []
            local_subnet = tunnel_data.get('local_subnet')
            remote_subnet = tunnel_data.get('remote_subnet')
            if local_subnet or remote_subnet:
                ts = TrafficSelector(
                    local_subnets=[NetworkSubnet.from_cidr(local_subnet)] if local_subnet else [],
                    remote_subnets=[NetworkSubnet.from_cidr(remote_subnet)] if remote_subnet else []
                )
                traffic_selectors.append(ts)
            
            # Build TunnelConfig
            return TunnelConfig(
                id=tunnel_data['id'],
                name=tunnel_data['name'],
                type=ConnectionType.SITE_TO_SITE,
                local=local_config,
                peer=peer_config,
                ike_proposal=ike_proposal,
                esp_proposal=esp_proposal,
                traffic_selectors=traffic_selectors,
                enabled=tunnel_data.get('auto_start', True)
            )
        except Exception as e:
            self.logger.error(f"Failed to build tunnel config: {e}")
            return None
    
    def _report_tunnel_stats(self):
        """Report tunnel statistics to server."""
        if not self.api_client or not self.device_id:
            return
        
        try:
            tunnels = self.tunnel_manager.list_tunnels()
            
            for tunnel in tunnels:
                stats = self.tunnel_manager.get_tunnel_stats(tunnel['id'])
                if stats:
                    self.api_client.update_tunnel_status(
                        tunnel['id'],
                        {
                            'ike_state': stats.get('ike_state', 'disconnected'),
                            'child_state': stats.get('child_state', 'disconnected'),
                            'bytes_in': stats.get('bytes_in', 0),
                            'bytes_out': stats.get('bytes_out', 0),
                            'packets_in': stats.get('packets_in', 0),
                            'packets_out': stats.get('packets_out', 0),
                            'latency_ms': stats.get('latency_ms'),
                            'packet_loss_percent': stats.get('packet_loss_percent')
                        }
                    )
            
            if tunnels:
                self.logger.debug(f"Reported stats for {len(tunnels)} tunnels")
            
        except Exception as e:
            self.logger.error(f"Tunnel stats reporting error: {e}")
    
    def get_health_status(self) -> HealthStatus:
        """
        Get current health status.
        
        Returns:
            HealthStatus instance
        """
        tunnels = self.tunnel_manager.list_tunnels() if self.tunnel_manager else []
        resources = get_system_resources()
        
        tunnels_up = sum(1 for t in tunnels if t.get('status') == 'up')
        tunnels_down = sum(1 for t in tunnels if t.get('status') == 'down')
        
        errors = []
        warnings = []
        
        # Check for issues
        if tunnels_down > 0:
            warnings.append(f"{tunnels_down} tunnels are down")
        
        if resources.get('cpu', 0) > 90:
            warnings.append("High CPU usage")
        
        if resources.get('memory', 0) > 90:
            warnings.append("High memory usage")
        
        return HealthStatus(
            healthy=len(errors) == 0,
            service_running=self._running,
            tunnels_total=len(tunnels),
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
        self.logger.info("Stopping Windows IPsec Agent")
        
        self._running = False
        self._stop_event.set()
        
        # Wait for threads
        if self._heartbeat_thread:
            self._heartbeat_thread.join(timeout=5)
        if self._sync_thread:
            self._sync_thread.join(timeout=5)
        
        # Shutdown components
        if self.tunnel_manager:
            self.tunnel_manager.shutdown()
        if self.policy_manager:
            self.policy_manager.shutdown()
        if self.wfp_manager:
            self.wfp_manager.shutdown()
        
        self.logger.info("Windows IPsec Agent stopped")
    
    def run(self):
        """Run agent in foreground."""
        print("DEBUG: run() called", flush=True)
        try:
            self.start()
        except SystemExit as e:
            # Capture SystemExit to see why the process is quitting early
            print(f"DEBUG: SystemExit raised in start(): code={e.code}", flush=True)
            raise
        except Exception as e:
            print(f"DEBUG: Exception in start(): {e}", flush=True)
            raise
        
        # Ensure _running is True so the foreground loop stays alive
        if not self._running:
            print("DEBUG: _running was False after start(); forcing to True to keep process alive", flush=True)
            self._running = True

        print(f"DEBUG: After start(), _running = {self._running}", flush=True)
        
        # Setup signal handlers
        try:
            signal.signal(signal.SIGINT, lambda s, f: self.stop())
            signal.signal(signal.SIGTERM, lambda s, f: self.stop())
        except Exception as e:
            print(f"DEBUG: Exception setting up signals: {e}", flush=True)
        
        print("DEBUG: Entering main loop", flush=True)
        # Keep running until stopped
        loop_count = 0
        while self._running:
            loop_count += 1
            if loop_count % 10 == 1:
                print(f"DEBUG: Loop iteration {loop_count}, _running={self._running}", flush=True)
            time.sleep(1)

        print(f"DEBUG: Exited main loop after {loop_count} iterations", flush=True)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Windows IPsec Agent')
    parser.add_argument(
        '-c', '--config',
        help='Path to configuration file',
        default=None
    )
    parser.add_argument(
        '--version',
        action='version',
        version=f'Windows IPsec Agent v{WindowsIPsecAgent.VERSION}'
    )
    
    args = parser.parse_args()
    
    agent = WindowsIPsecAgent(args.config)
    agent.run()


if __name__ == '__main__':
    # Print when interpreter is exiting to diagnose early termination
    atexit.register(lambda: print("DEBUG: atexit hook fired", flush=True))
    try:
        main()
        # Failsafe: if main() returns, keep process alive for debugging
        import time
        print("DEBUG: main() returned; entering failsafe sleep loop", flush=True)
        while True:
            time.sleep(30)
    except SystemExit as e:
        print(f"DEBUG: SystemExit at top-level: code={e.code}", flush=True)
        raise
    except Exception as e:
        print(f"DEBUG: Exception at top-level: {e}", flush=True)
        import traceback
        traceback.print_exc()
        raise
