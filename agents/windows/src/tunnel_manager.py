"""
Windows Tunnel Manager

Manages IPsec tunnel lifecycle on Windows systems.
"""

import os
import json
import time
import logging
import threading
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime

from common.models import (
    TunnelConfig,
    TunnelStatus,
    TunnelStats
)
from wfp_manager import WFPManager
from policy_manager import WindowsPolicyManager
from wintun_adapter import WintunAdapter
from route_manager import RouteManager
from packet_forwarder import TunnelPacketForwarder
from packet_forwarder import TunnelPacketForwarder

logger = logging.getLogger(__name__)


class WindowsTunnelManager:
    """
    Windows IPsec tunnel manager.
    
    Manages the lifecycle of IPsec tunnels including establishment,
    monitoring, rekeying, and teardown.
    """
    
    def __init__(
        self,
        wfp_manager: WFPManager = None,
        policy_manager: WindowsPolicyManager = None,
        wintun_dll_path: str = None
    ):
        """
        Initialize tunnel manager.
        
        Args:
            wfp_manager: WFP manager instance
            policy_manager: Policy manager instance
            wintun_dll_path: Path to wintun.dll (for virtual adapter mode)
        """
        self.wfp = wfp_manager or WFPManager()
        self.policy_manager = policy_manager or WindowsPolicyManager(self.wfp)
        
        # Virtual adapter mode (fallback when WFP unavailable)
        self.wintun_adapter: Optional[WintunAdapter] = None
        self.route_manager: Optional[RouteManager] = None
        self.packet_forwarder: Optional[TunnelPacketForwarder] = None
        self.wintun_dll_path = wintun_dll_path
        self._use_virtual_adapter = False
        self._next_tunnel_ip_index = 1  # For allocating virtual IPs
        
        self._tunnels: Dict[str, TunnelConfig] = {}
        self._tunnel_stats: Dict[str, TunnelStats] = {}
        self._tunnel_virtual_ips: Dict[str, Tuple[str, str]] = {}  # tunnel_id -> (local_ip, peer_ip)
        self._monitoring_thread: Optional[threading.Thread] = None
        self._stop_monitoring = threading.Event()
        self._lock = threading.Lock()
    
    def initialize(self) -> bool:
        """Initialize tunnel manager."""
        success = self.policy_manager.initialize()
        
        # Check if WFP is available
        if not self.wfp.engine_handle:
            logger.info("WFP unavailable, switching to virtual adapter mode")
            self._use_virtual_adapter = True
            
            # Initialize Wintun adapter
            logger.info(f"Creating Wintun adapter with DLL path: {self.wintun_dll_path}")
            self.wintun_adapter = WintunAdapter(self.wintun_dll_path)
            
            logger.info("Creating Wintun adapter 'UnifiedIPsec'...")
            if not self.wintun_adapter.create_adapter("UnifiedIPsec", "IPsec"):
                logger.error("Failed to create Wintun adapter")
                return False
            logger.info(f"Adapter handle: {self.wintun_adapter._adapter}")
            
            # Initialize route manager
            logger.info("Initializing route manager...")
            self.route_manager = RouteManager()
            
            # Initialize packet forwarder
            logger.info("Initializing packet forwarder...")
            self.packet_forwarder = TunnelPacketForwarder()
            
            # Start Wintun session
            logger.info("Starting Wintun session...")
            if not self.wintun_adapter.start_session():
                logger.error("Failed to start Wintun session")
                return False
            logger.info(f"Session handle: {self.wintun_adapter._session}")
            
            # Set packet callback for received packets from adapter
            self.wintun_adapter.set_packet_callback(self._handle_packet_from_adapter)
            
            # Set callback for packets from peer to adapter
            self.packet_forwarder.set_packet_to_adapter_callback(self._handle_packet_to_adapter)
            
            # Start reading packets
            self.wintun_adapter.start_reading()
            
            # Bring adapter up
            self.route_manager.set_adapter_up("UnifiedIPsec")
            
            logger.info("Virtual adapter mode initialized successfully")
        else:
            logger.info("Using WFP mode for tunnel management")
            logger.warning("Tunnel monitoring disabled in simulation mode")
        
        return success
    
    def _start_monitoring(self):
        """Start tunnel monitoring thread."""
        if self._monitoring_thread is None or not self._monitoring_thread.is_alive():
            self._stop_monitoring.clear()
            self._monitoring_thread = threading.Thread(
                target=self._monitor_tunnels,
                daemon=True
            )
            self._monitoring_thread.start()
            logger.info("Started tunnel monitoring")
    
    def _stop_monitoring_thread(self):
        """Stop monitoring thread."""
        self._stop_monitoring.set()
        if self._monitoring_thread:
            self._monitoring_thread.join(timeout=5)
    
    def _monitor_tunnels(self):
        """Monitor tunnel status periodically."""
        while not self._stop_monitoring.is_set():
            try:
                self._update_tunnel_stats()
            except Exception as e:
                logger.error(f"Error monitoring tunnels: {e}")
            
            # Check every 10 seconds
            self._stop_monitoring.wait(10)
    
    def _handle_packet_from_adapter(self, packet_data: bytes):
        """Handle packets received from virtual adapter (to be sent to peer)."""
        try:
            # Determine which tunnel should handle this packet
            # For now, forward to first active tunnel
            # TODO: Implement proper routing based on destination IP
            
            with self._lock:
                active_tunnels = [
                    tid for tid, stats in self._tunnel_stats.items()
                    if stats.status == TunnelStatus.UP
                ]
            
            if not active_tunnels:
                logger.debug(f"No active tunnel for outbound packet: {len(packet_data)} bytes")
                return
            
            # Forward to first active tunnel
            tunnel_id = active_tunnels[0]
            
            if self.packet_forwarder.forward_packet_to_peer(tunnel_id, packet_data):
                # Update stats
                with self._lock:
                    if tunnel_id in self._tunnel_stats:
                        stats = self._tunnel_stats[tunnel_id]
                        stats.bytes_out += len(packet_data)
                        stats.packets_out += 1
                        stats.last_activity = datetime.utcnow()
        
        except Exception as e:
            logger.error(f"Error handling packet from adapter: {e}")
    
    def _handle_packet_to_adapter(self, packet_data: bytes):
        """Handle packets to be sent to virtual adapter (received from peer)."""
        try:
            if self.wintun_adapter and self.wintun_adapter.is_ready():
                if self.wintun_adapter.send_packet(packet_data):
                    logger.debug(f"Forwarded packet to adapter: {len(packet_data)} bytes")
                else:
                    logger.warning(f"Failed to send packet to adapter")
        
        except Exception as e:
            logger.error(f"Error handling packet to adapter: {e}")
    
    def _update_tunnel_stats(self):
        """Update statistics for all tunnels."""
        with self._lock:
            for tunnel_id, tunnel in self._tunnels.items():
                try:
                    stats = self._get_tunnel_stats(tunnel_id)
                    if stats:
                        self._tunnel_stats[tunnel_id] = stats
                except Exception as e:
                    logger.debug(f"Error getting stats for {tunnel_id}: {e}")
    
    def _allocate_tunnel_ips(self, tunnel_id: str) -> Tuple[str, str]:
        """
        Allocate virtual IP pair for tunnel.
        
        Args:
            tunnel_id: Tunnel ID
        
        Returns:
            Tuple of (local_ip, peer_ip)
        """
        # Use 10.255.x.y/30 subnet per tunnel
        subnet_index = self._next_tunnel_ip_index
        self._next_tunnel_ip_index += 1
        
        # Calculate IPs: 10.255.(subnet_index // 64).((subnet_index % 64) * 4)
        octet3 = subnet_index // 64
        octet4_base = (subnet_index % 64) * 4
        
        local_ip = f"10.255.{octet3}.{octet4_base + 1}"
        peer_ip = f"10.255.{octet3}.{octet4_base + 2}"
        
        logger.info(f"Allocated tunnel IPs for {tunnel_id}: {local_ip} <-> {peer_ip}")
        return local_ip, peer_ip
    
    def _get_tunnel_stats(self, tunnel_id: str) -> Optional[TunnelStats]:
        """
        Get current statistics for a tunnel.
        
        Args:
            tunnel_id: Tunnel ID
        
        Returns:
            TunnelStats instance
        """
        # Get WFP SA statistics
        wfp_stats = self.wfp.get_sa_stats(tunnel_id)
        
        # Get existing stats or create new
        existing = self._tunnel_stats.get(tunnel_id)
        
        # Determine status
        status = TunnelStatus.DOWN
        if wfp_stats:
            status = TunnelStatus.UP
        elif existing and existing.status == TunnelStatus.UP:
            # Was up, now might be rekeying
            status = TunnelStatus.REKEYING
        
        return TunnelStats(
            tunnel_id=tunnel_id,
            status=status,
            uptime=existing.uptime + 10 if existing and status == TunnelStatus.UP else 0,
            bytes_in=sum(s.get('bytes_in', 0) for s in wfp_stats),
            bytes_out=sum(s.get('bytes_out', 0) for s in wfp_stats),
            packets_in=sum(s.get('packets_in', 0) for s in wfp_stats),
            packets_out=sum(s.get('packets_out', 0) for s in wfp_stats),
            last_activity=datetime.utcnow() if wfp_stats else None,
            rekey_count=existing.rekey_count if existing else 0,
            established_time=existing.established_time if existing else None
        )
    
    def add_tunnel(self, tunnel: TunnelConfig, route_metric: int = 10) -> bool:
        """
        Add and establish a tunnel.
        
        Args:
            tunnel: Tunnel configuration
            route_metric: Metric for routes (lower = higher priority, 0 = highest)
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Adding tunnel: {tunnel.name}")
            
            with self._lock:
                if self._use_virtual_adapter:
                    # Virtual adapter mode: set up IP and routes
                    local_ip, peer_ip = self._allocate_tunnel_ips(tunnel.id)
                    self._tunnel_virtual_ips[tunnel.id] = (local_ip, peer_ip)
                    
                    # Set adapter IP on first tunnel
                    if len(self._tunnels) == 0:
                        if not self.route_manager.set_adapter_ip("UnifiedIPsec", local_ip, "255.255.255.252"):
                            logger.error(f"Failed to set adapter IP for tunnel: {tunnel.name}")
                            return False
                    
                    # Add routes for remote subnets
                    for ts in tunnel.traffic_selectors:
                        for remote_subnet in ts.remote_subnets:
                            if not self.route_manager.add_route_cidr(
                                str(remote_subnet),
                                peer_ip,  # Route through peer's virtual IP
                                metric=route_metric
                            ):
                                logger.warning(f"Failed to add route for {remote_subnet}")
                    
                    # Add tunnel to packet forwarder
                    if not self.packet_forwarder.add_tunnel(
                        tunnel.id,
                        tunnel.peer.address,
                        tunnel.peer.nat_t_port
                    ):
                        logger.error(f"Failed to add tunnel to forwarder: {tunnel.name}")
                        return False
                    
                    logger.info(f"Virtual tunnel configured: {local_ip} <-> {peer_ip}")
                else:
                    # WFP mode: apply policy
                    if not self.policy_manager.apply_tunnel_config(tunnel):
                        logger.error(f"Failed to apply policy for tunnel: {tunnel.name}")
                        return False
                
                # Store tunnel config
                self._tunnels[tunnel.id] = tunnel
                
                # Initialize stats
                self._tunnel_stats[tunnel.id] = TunnelStats(
                    tunnel_id=tunnel.id,
                    status=TunnelStatus.UP if self._use_virtual_adapter else TunnelStatus.ESTABLISHING,
                    established_time=datetime.utcnow()
                )
            
            logger.info(f"Tunnel added successfully: {tunnel.name}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to add tunnel: {e}")
            return False
    
    def remove_tunnel(self, tunnel_id: str) -> bool:
        """
        Remove and tear down a tunnel.
        
        Args:
            tunnel_id: Tunnel ID
        
        Returns:
            True if successful
        """
        try:
            logger.info(f"Removing tunnel: {tunnel_id}")
            
            with self._lock:
                if self._use_virtual_adapter:
                    # Remove from packet forwarder
                    if self.packet_forwarder:
                        self.packet_forwarder.remove_tunnel(tunnel_id)
                    
                    # Remove routes for this tunnel
                    if tunnel_id in self._tunnel_virtual_ips:
                        _, peer_ip = self._tunnel_virtual_ips[tunnel_id]
                        self.route_manager.flush_routes_for_gateway(peer_ip)
                        del self._tunnel_virtual_ips[tunnel_id]
                else:
                    # Remove WFP policy
                    if not self.policy_manager.remove_tunnel_config(tunnel_id):
                        logger.warning(f"Policy removal failed for: {tunnel_id}")
                
                # Remove from tracking
                if tunnel_id in self._tunnels:
                    del self._tunnels[tunnel_id]
                if tunnel_id in self._tunnel_stats:
                    del self._tunnel_stats[tunnel_id]
            
            logger.info(f"Tunnel removed: {tunnel_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to remove tunnel: {e}")
            return False
    
    def update_tunnel(self, tunnel: TunnelConfig) -> bool:
        """
        Update tunnel configuration.
        
        Args:
            tunnel: Updated tunnel configuration
        
        Returns:
            True if successful
        """
        # Remove and re-add for clean update
        if tunnel.id in self._tunnels:
            self.remove_tunnel(tunnel.id)
        
        return self.add_tunnel(tunnel)
    
    def get_tunnel(self, tunnel_id: str) -> Optional[TunnelConfig]:
        """Get tunnel by ID."""
        return self._tunnels.get(tunnel_id)
    
    def list_tunnels(self) -> List[Dict[str, Any]]:
        """
        List all tunnels with status.
        
        Returns:
            List of tunnel info dictionaries
        """
        result = []
        
        with self._lock:
            for tunnel_id, tunnel in self._tunnels.items():
                stats = self._tunnel_stats.get(tunnel_id)
                
                result.append({
                    'id': tunnel_id,
                    'name': tunnel.name,
                    'type': tunnel.type.value,
                    'peer': tunnel.peer.address,
                    'status': stats.status.value if stats else 'unknown',
                    'uptime': stats.uptime if stats else 0,
                    'bytes_in': stats.bytes_in if stats else 0,
                    'bytes_out': stats.bytes_out if stats else 0,
                    'enabled': tunnel.enabled
                })
        
        return result
    
    def get_tunnel_status(self, tunnel_id: str) -> Optional[TunnelStats]:
        """
        Get tunnel status.
        
        Args:
            tunnel_id: Tunnel ID
        
        Returns:
            TunnelStats instance
        """
        return self._tunnel_stats.get(tunnel_id)
    
    def get_all_stats(self) -> List[TunnelStats]:
        """Get stats for all tunnels."""
        return list(self._tunnel_stats.values())
    
    def get_tunnel_stats(self, tunnel_id: str) -> Optional[Dict[str, Any]]:
        """
        Get tunnel statistics as dictionary.
        
        Args:
            tunnel_id: Tunnel ID
        
        Returns:
            Stats dictionary
        """
        stats = self._tunnel_stats.get(tunnel_id)
        if not stats:
            return None
        
        result = {
            'tunnel_id': tunnel_id,
            'status': stats.status.value,
            'ike_state': 'established' if stats.status == TunnelStatus.UP else 'disconnected',
            'child_state': 'established' if stats.status == TunnelStatus.UP else 'disconnected',
            'uptime': stats.uptime,
            'bytes_in': stats.bytes_in,
            'bytes_out': stats.bytes_out,
            'packets_in': stats.packets_in,
            'packets_out': stats.packets_out,
            'latency_ms': None,  # TODO: Implement latency measurement
            'packet_loss_percent': None,  # TODO: Implement packet loss measurement
            'rekey_count': stats.rekey_count,
            'established_time': stats.established_time.isoformat() if stats.established_time else None
        }
        
        # Include forwarder stats if available
        if self._use_virtual_adapter and self.packet_forwarder:
            forwarder_stats = self.packet_forwarder.get_tunnel_stats(tunnel_id)
            if forwarder_stats:
                result['forwarder'] = forwarder_stats
        
        return result
    
    def trigger_rekey(self, tunnel_id: str) -> bool:
        """
        Trigger manual rekey of tunnel.
        
        Args:
            tunnel_id: Tunnel ID
        
        Returns:
            True if successful
        """
        try:
            if tunnel_id not in self._tunnels:
                logger.warning(f"Tunnel not found: {tunnel_id}")
                return False
            
            logger.info(f"Triggering rekey for tunnel: {tunnel_id}")
            
            # Update status
            if tunnel_id in self._tunnel_stats:
                stats = self._tunnel_stats[tunnel_id]
                stats.status = TunnelStatus.REKEYING
                stats.rekey_count += 1
            
            # Flush SAs to trigger rekey
            self.wfp.flush_sas(tunnel_id)
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to trigger rekey: {e}")
            return False
    
    def establish_tunnel(self, tunnel_id: str) -> bool:
        """
        Explicitly establish/re-establish tunnel.
        
        Args:
            tunnel_id: Tunnel ID
        
        Returns:
            True if successful
        """
        tunnel = self._tunnels.get(tunnel_id)
        if not tunnel:
            return False
        
        return self.update_tunnel(tunnel)
    
    def disconnect_tunnel(self, tunnel_id: str) -> bool:
        """
        Disconnect tunnel (keep config).
        
        Args:
            tunnel_id: Tunnel ID
        
        Returns:
            True if successful
        """
        try:
            if tunnel_id not in self._tunnels:
                return False
            
            # Remove policy but keep config
            self.policy_manager.remove_tunnel_config(tunnel_id)
            
            # Update status
            if tunnel_id in self._tunnel_stats:
                self._tunnel_stats[tunnel_id].status = TunnelStatus.DOWN
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to disconnect tunnel: {e}")
            return False
    
    def sync_tunnels(self, tunnels: List[TunnelConfig]) -> Dict[str, bool]:
        """
        Synchronize tunnels with desired state.
        
        Args:
            tunnels: List of desired tunnel configurations
        
        Returns:
            Dictionary of tunnel_id -> success status
        """
        results = {}
        desired_ids = {t.id for t in tunnels}
        current_ids = set(self._tunnels.keys())
        
        # Remove tunnels that shouldn't exist
        for tunnel_id in current_ids - desired_ids:
            results[tunnel_id] = self.remove_tunnel(tunnel_id)
        
        # Add or update tunnels
        for tunnel in tunnels:
            if tunnel.enabled:
                if tunnel.id in self._tunnels:
                    # Check if config changed
                    current = self._tunnels[tunnel.id]
                    if current.to_dict() != tunnel.to_dict():
                        results[tunnel.id] = self.update_tunnel(tunnel)
                    else:
                        results[tunnel.id] = True
                else:
                    results[tunnel.id] = self.add_tunnel(tunnel)
            elif tunnel.id in self._tunnels:
                results[tunnel.id] = self.remove_tunnel(tunnel.id)
        
        return results
    
    def shutdown(self):
        """Shutdown tunnel manager."""
        logger.info("Shutting down tunnel manager")
        
        # Stop monitoring
        self._stop_monitoring_thread()
        
        # Remove all tunnels
        for tunnel_id in list(self._tunnels.keys()):
            self.remove_tunnel(tunnel_id)
        
        # Cleanup virtual adapter if used
        if self._use_virtual_adapter:
            if self.packet_forwarder:
                self.packet_forwarder.shutdown()
            if self.route_manager:
                self.route_manager.cleanup()
            if self.wintun_adapter:
                self.wintun_adapter.close_adapter()
        
        # Shutdown policy manager
        self.policy_manager.shutdown()
