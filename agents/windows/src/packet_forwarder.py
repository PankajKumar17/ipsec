"""
Packet Forwarder for IPsec Tunnels

Handles packet encapsulation, forwarding, and decapsulation for virtual adapter tunnels.
"""

import os
import socket
import struct
import logging
import threading
from typing import Dict, Optional, Callable
from datetime import datetime

logger = logging.getLogger(__name__)


class TunnelPacketForwarder:
    """
    Forwards packets between virtual adapter and remote peers via UDP.
    
    Handles simple encapsulation for now (can be extended to IPsec ESP/AH).
    """
    
    # Simple encapsulation header: version(1) + tunnel_id(16) + length(4)
    HEADER_FORMAT = '!B16sI'
    HEADER_SIZE = struct.calcsize(HEADER_FORMAT)
    PROTOCOL_VERSION = 1
    
    def __init__(self):
        """Initialize packet forwarder."""
        self._tunnels: Dict[str, Dict] = {}  # tunnel_id -> {socket, peer_addr, stats}
        self._receive_threads: Dict[str, threading.Thread] = {}
        self._running = False
        self._lock = threading.Lock()
        
        # Callbacks
        self._packet_to_adapter_callback: Optional[Callable] = None
    
    def set_packet_to_adapter_callback(self, callback: Callable[[bytes], None]):
        """
        Set callback for packets to be sent to virtual adapter.
        
        Args:
            callback: Function to call with decapsulated packet data
        """
        self._packet_to_adapter_callback = callback
    
    def add_tunnel(
        self,
        tunnel_id: str,
        peer_address: str,
        peer_port: int = 4500,
        local_port: int = None
    ) -> bool:
        """
        Add a tunnel for packet forwarding.
        
        Args:
            tunnel_id: Unique tunnel identifier
            peer_address: Remote peer IP address
            peer_port: Remote peer UDP port
            local_port: Local UDP port (auto-assigned if None)
        
        Returns:
            True if successful
        """
        try:
            with self._lock:
                if tunnel_id in self._tunnels:
                    logger.warning(f"Tunnel already exists: {tunnel_id}")
                    return True
                
                # Create UDP socket for tunnel
                sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                
                # Bind to local port
                if local_port:
                    sock.bind(('0.0.0.0', local_port))
                else:
                    sock.bind(('0.0.0.0', 0))  # Auto-assign port
                
                actual_port = sock.getsockname()[1]
                
                # Set non-blocking with timeout for clean shutdown
                sock.settimeout(1.0)
                
                # Store tunnel info
                self._tunnels[tunnel_id] = {
                    'socket': sock,
                    'peer_address': peer_address,
                    'peer_port': peer_port,
                    'local_port': actual_port,
                    'bytes_sent': 0,
                    'bytes_received': 0,
                    'packets_sent': 0,
                    'packets_received': 0,
                    'last_activity': datetime.utcnow()
                }
                
                # Start receive thread for this tunnel
                self._start_receive_thread(tunnel_id)
                
                logger.info(
                    f"Tunnel {tunnel_id} ready: "
                    f"local port {actual_port} -> {peer_address}:{peer_port}"
                )
                return True
                
        except Exception as e:
            logger.error(f"Failed to add tunnel {tunnel_id}: {e}")
            return False
    
    def remove_tunnel(self, tunnel_id: str) -> bool:
        """
        Remove a tunnel and stop forwarding.
        
        Args:
            tunnel_id: Tunnel identifier
        
        Returns:
            True if successful
        """
        try:
            with self._lock:
                if tunnel_id not in self._tunnels:
                    logger.warning(f"Tunnel not found: {tunnel_id}")
                    return True
                
                tunnel = self._tunnels[tunnel_id]
                
                # Close socket
                try:
                    tunnel['socket'].close()
                except:
                    pass
                
                # Remove from tracking
                del self._tunnels[tunnel_id]
                
                logger.info(f"Tunnel removed: {tunnel_id}")
                return True
                
        except Exception as e:
            logger.error(f"Failed to remove tunnel {tunnel_id}: {e}")
            return False
    
    def forward_packet_to_peer(self, tunnel_id: str, packet_data: bytes) -> bool:
        """
        Forward a packet from virtual adapter to remote peer.
        
        Args:
            tunnel_id: Tunnel identifier
            packet_data: Raw packet data from virtual adapter
        
        Returns:
            True if successful
        """
        with self._lock:
            tunnel = self._tunnels.get(tunnel_id)
        
        if not tunnel:
            logger.debug(f"Tunnel not found for forwarding: {tunnel_id}")
            return False
        
        try:
            # Encapsulate packet
            tunnel_id_bytes = tunnel_id.encode('utf-8').ljust(16, b'\x00')[:16]
            header = struct.pack(
                self.HEADER_FORMAT,
                self.PROTOCOL_VERSION,
                tunnel_id_bytes,
                len(packet_data)
            )
            
            encapsulated = header + packet_data
            
            # Send to peer
            tunnel['socket'].sendto(
                encapsulated,
                (tunnel['peer_address'], tunnel['peer_port'])
            )
            
            # Update stats
            with self._lock:
                tunnel['bytes_sent'] += len(encapsulated)
                tunnel['packets_sent'] += 1
                tunnel['last_activity'] = datetime.utcnow()
            
            logger.debug(
                f"Forwarded packet to {tunnel['peer_address']}:{tunnel['peer_port']}: "
                f"{len(packet_data)} bytes"
            )
            return True
            
        except Exception as e:
            logger.error(f"Failed to forward packet: {e}")
            return False
    
    def _start_receive_thread(self, tunnel_id: str):
        """Start receive thread for a tunnel."""
        self._running = True
        
        thread = threading.Thread(
            target=self._receive_loop,
            args=(tunnel_id,),
            daemon=True,
            name=f"TunnelRx-{tunnel_id[:8]}"
        )
        thread.start()
        
        self._receive_threads[tunnel_id] = thread
        logger.debug(f"Started receive thread for tunnel {tunnel_id}")
    
    def _receive_loop(self, tunnel_id: str):
        """Receive and process packets for a tunnel."""
        logger.info(f"[{tunnel_id}] Receive loop started, waiting for packets...")
        
        while self._running:
            try:
                with self._lock:
                    tunnel = self._tunnels.get(tunnel_id)
                
                if not tunnel:
                    break
                
                sock = tunnel['socket']
                
                try:
                    # Receive packet with timeout
                    data, addr = sock.recvfrom(65536)
                    
                    if not data:
                        continue
                    
                    logger.info(
                        f"[{tunnel_id}] Received UDP packet from {addr[0]}:{addr[1]}: "
                        f"{len(data)} bytes"
                    )
                    
                    # Verify it's from expected peer
                    if addr[0] != tunnel['peer_address']:
                        logger.warning(
                            f"Received packet from unexpected peer: {addr[0]} "
                            f"(expected {tunnel['peer_address']})"
                        )
                        # Still process it - might be NAT changing the address
                        # continue
                    
                    # Decapsulate packet
                    if len(data) < self.HEADER_SIZE:
                        logger.warning(f"Packet too small: {len(data)} bytes")
                        continue
                    
                    header = data[:self.HEADER_SIZE]
                    payload = data[self.HEADER_SIZE:]
                    
                    version, recv_tunnel_id_bytes, payload_len = struct.unpack(
                        self.HEADER_FORMAT,
                        header
                    )
                    
                    # Verify header
                    if version != self.PROTOCOL_VERSION:
                        logger.warning(f"Unknown protocol version: {version}")
                        continue
                    
                    if payload_len != len(payload):
                        logger.warning(
                            f"Payload length mismatch: "
                            f"header={payload_len}, actual={len(payload)}"
                        )
                        continue
                    
                    # Update stats
                    with self._lock:
                        tunnel['bytes_received'] += len(data)
                        tunnel['packets_received'] += 1
                        tunnel['last_activity'] = datetime.utcnow()
                    
                    # Forward to virtual adapter via callback
                    if self._packet_to_adapter_callback:
                        logger.info(
                            f"[{tunnel_id}] Forwarding {len(payload)} bytes to virtual adapter"
                        )
                        self._packet_to_adapter_callback(payload)
                    else:
                        logger.warning(f"[{tunnel_id}] No callback set to forward packet to adapter!")
                    
                    logger.info(
                        f"[{tunnel_id}] Packet processed: {len(payload)} bytes from {addr[0]}:{addr[1]}"
                    )
                
                except socket.timeout:
                    continue
                except Exception as e:
                    if self._running:
                        logger.error(f"Error receiving packet: {e}")
            
            except Exception as e:
                logger.error(f"Error in receive loop for {tunnel_id}: {e}")
                if not self._running:
                    break
        
        logger.debug(f"Receive loop stopped for tunnel {tunnel_id}")
    
    def get_tunnel_stats(self, tunnel_id: str) -> Optional[Dict]:
        """
        Get statistics for a tunnel.
        
        Args:
            tunnel_id: Tunnel identifier
        
        Returns:
            Statistics dictionary
        """
        with self._lock:
            tunnel = self._tunnels.get(tunnel_id)
            
            if not tunnel:
                return None
            
            return {
                'tunnel_id': tunnel_id,
                'peer_address': tunnel['peer_address'],
                'peer_port': tunnel['peer_port'],
                'local_port': tunnel['local_port'],
                'bytes_sent': tunnel['bytes_sent'],
                'bytes_received': tunnel['bytes_received'],
                'packets_sent': tunnel['packets_sent'],
                'packets_received': tunnel['packets_received'],
                'last_activity': tunnel['last_activity'].isoformat() if tunnel['last_activity'] else None
            }
    
    def get_all_tunnel_stats(self) -> Dict[str, Dict]:
        """Get statistics for all tunnels."""
        with self._lock:
            return {
                tid: self.get_tunnel_stats(tid)
                for tid in self._tunnels.keys()
            }
    
    def shutdown(self):
        """Shutdown forwarder and close all tunnels."""
        logger.info("Shutting down packet forwarder")
        self._running = False
        
        # Wait for receive threads
        for thread in self._receive_threads.values():
            if thread.is_alive():
                thread.join(timeout=2)
        
        # Close all sockets
        with self._lock:
            for tunnel_id in list(self._tunnels.keys()):
                self.remove_tunnel(tunnel_id)
        
        logger.info("Packet forwarder shutdown complete")
